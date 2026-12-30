"""Unified carbon-program resolver: one channel, exactly one price source.

Every carbon path routes through the same two fleet quantities —
``emission_rate`` (tCO2/MWh) and a per-generator membership weight ``m[g]`` —
so backcast and forecast share one structure
(``docs/records/misc/emissions-mass-cap-plan-2026-07.md`` §3). The effective
carbon cost on a member generator is always ``emission_rate[g] * m[g] *
p_allowance``; only the *source* of ``p_allowance`` differs:

* **Adder path** (the faithful RGGI/CARB representation): a known-ex-ante
  allowance price — measured in backcast, projected forward — folded into
  marginal cost. This is what CAISO/NYISO/NEISO use, because RGGI/CARB clear
  in a banked, multi-sector market this power model does not contain (plan §2).
* **Row path** (the PP-2.1 IPM-parity mechanism, opt-in): a genuine
  power-sector mass budget whose LP dual is the endogenous allowance price.
  Faithfully represents EPA 111(d)/CSAPR or a user scenario cap — a
  power-sector-only, no-bank scenario price (plan §2, §8), NOT the RGGI/CARB
  market price.

:func:`resolve_carbon_program` returns the ISO's active resolution for a year
with EXACTLY ONE of ``price_adder`` / ``cap_spec`` set (invariant-asserted).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from market_sim.config.constants import (
    CAP_AND_TRADE_PROGRAMS,
    CARB_ALLOWANCE_BUDGET,
    INFLATION_RATE,
    PJM_RGGI_ALLOWANCE_PRICE_PER_TONNE,
    REAL_DOLLAR_BASE_YEAR,
    RGGI_MEMBER_STATES_BY_YEAR,
    RGGI_STATE_CO2_BUDGET,
    RGGI_VIRGINIA_REENTRY_YEAR,
    SHORT_TON_TO_METRIC_TONNE,
    STATE_CARBON_PRICE_BY_ISO,
    CapAndTradeProgram,
)
from market_sim.config.iso_configs import get_iso_config
from market_sim.config.scenarios import ScenarioConfig


@dataclass(frozen=True)
class MassCapSpec:
    """A single power-sector emissions mass-cap for the LP row path.

    Attributes:
        membership: Per-zone membership weight ``m_zone`` (len ``n_zones``);
            the dispatch builder broadcasts it to generators via
            ``fleet.zone_idx`` and multiplies by ``emission_rate`` to form the
            cap-row coefficient. Import/flow columns get zero coefficient.
        cap_tons: The annual emissions budget (tons CO2) — the row upper bound.
        label: Short program/pollutant label (e.g. ``"co2"``), surfaced on the
            reported allowance price.
    """

    membership: np.ndarray
    cap_tons: float
    label: str = "co2"


@dataclass(frozen=True)
class CarbonProgramResolution:
    """The active carbon-program resolution for one (ISO, year, solve).

    Exactly one of :attr:`price_adder` / :attr:`cap_spec` is non-``None`` — the
    core two-source design invariant (plan §6). ``membership`` is always set.

    Attributes:
        membership: Per-zone membership weight ``m_zone`` (len ``n_zones``).
        price_adder: The exogenous allowance price ($/tCO2) on the adder path,
            or ``None`` on the row path.
        cap_spec: The mass-cap row spec on the row path, or ``None`` on the
            adder path.
    """

    membership: np.ndarray
    price_adder: float | None = None
    cap_spec: MassCapSpec | None = None

    def __post_init__(self) -> None:
        has_adder = self.price_adder is not None
        has_cap = self.cap_spec is not None
        if has_adder == has_cap:
            raise ValueError(
                "CarbonProgramResolution must carry exactly one of "
                f"price_adder / cap_spec (got price_adder={self.price_adder!r}, "
                f"cap_spec={'set' if has_cap else None})"
            )


def _zone_share_for_year(year_shares: "dict[int, float] | None", year: int) -> float:
    """Return one zone's membership share for ``year`` from its ``{year: share}`` map.

    Exact match when available; otherwise holds at the nearest computed year
    (the fleet's state-mix composition is assumed static outside the derived
    window — a structural, forecast-reproducible assumption, never a
    residual-tuned choice, mirroring how :func:`projected_price` anchors on
    the last measured value). Returns ``0.0`` for an absent/empty map (a zone
    with no member-state fossil fleet at all).
    """
    if not year_shares:
        return 0.0
    if year in year_shares:
        return float(year_shares[year])
    nearest = min(year_shares, key=lambda y: abs(y - year))
    return float(year_shares[nearest])


def _membership(
    program: CapAndTradeProgram, zone_names: list[str], year: int
) -> np.ndarray:
    """Return the per-zone membership weight ``m_zone`` for ``program``/``year``.

    Uniform 1.0 on every load zone (0.0 on named external/import nodes) unless
    the program supplies a fractional ``zone_share`` map (PJM's multi-state
    roll-up zones), in which case each zone takes its mapped share for
    ``year`` (:func:`_zone_share_for_year`; absent zone → 0.0). This is the
    *zone-level* membership consumed by the adder path and by any generator a
    per-unit lookup can't resolve (see :func:`per_generator_membership`).
    Forecast-reproducible: state boundaries and zone definitions are fixed
    (plan §5).
    """
    if program.zone_share is not None:
        # A forward year takes the shares of the last year with its member set.
        forward = program.name == "RGGI" and year > max(RGGI_MEMBER_STATES_BY_YEAR)
        share_year = _rggi_membership_year(year) if forward else year
        return np.array(
            [
                _zone_share_for_year(program.zone_share.get(z), share_year)
                for z in zone_names
            ],
            dtype=float,
        )
    external = set(program.external_nodes)
    return np.array([0.0 if z in external else 1.0 for z in zone_names], dtype=float)


def measured_price(iso: str, year: int) -> float | None:
    """Return the measured backcast allowance price ($/tCO2), or ``None``.

    Looks up :data:`STATE_CARBON_PRICE_BY_ISO` — the CARB (CAISO) and RGGI
    (NYISO/NEISO) quarterly-auction annual averages, 2023-2025. ``None`` when
    the ISO has no measured series or the year is outside it.
    """
    series = STATE_CARBON_PRICE_BY_ISO.get(iso)
    if series is None or year not in series:
        return None
    return float(series[year])


def _carbon_price_series(iso: str, year: int) -> "dict[int, float] | None":
    """Return the measured allowance-price series that anchors projections.

    PJM's RGGI series lives in its own registry because its BACKCAST use is
    gated (``pjm_rggi_allowance_pricing``); its forecast anchor is the same
    measured auctions as NYISO/NEISO. It anchors years AFTER the measured
    window only, so a hindcast of a measured year stays under that gate.
    """
    if iso == "PJM":
        series = PJM_RGGI_ALLOWANCE_PRICE_PER_TONNE
        return series if year > max(series) else None
    return STATE_CARBON_PRICE_BY_ISO.get(iso)


def _escalate_real(anchor: float, last_year: int, year: int, rate: float) -> float:
    """Escalate a nominal anchor and state it in the model's constant dollars.

    The program escalators (RGGI reserve 7 %/yr, CARB floor 5 % + CPI) are
    NOMINAL rates, while every other forecast price is constant
    ``REAL_DOLLAR_BASE_YEAR`` dollars, so the nominal path is deflated at
    ``INFLATION_RATE``. A year at or before the anchor returns the anchor.
    """
    if year <= last_year:
        return anchor
    nominal = anchor * (1.0 + rate) ** (year - last_year)
    return nominal / (1.0 + INFLATION_RATE) ** (year - REAL_DOLLAR_BASE_YEAR)


def rggi_member_states(year: int) -> frozenset[str]:
    """Return the RGGI member states in ``year``.

    The enacted table (:data:`RGGI_MEMBER_STATES_BY_YEAR`) governs the years it
    covers. From :data:`RGGI_VIRGINIA_REENTRY_YEAR` the member set is the one
    that included Virginia; between the two the last tabled set holds.
    """
    if year in RGGI_MEMBER_STATES_BY_YEAR:
        return RGGI_MEMBER_STATES_BY_YEAR[year]
    return RGGI_MEMBER_STATES_BY_YEAR[_rggi_membership_year(year)]


def _rggi_membership_year(year: int) -> int:
    """Return the tabled year whose RGGI membership applies in ``year``."""
    if year >= RGGI_VIRGINIA_REENTRY_YEAR:
        return max(y for y, m in RGGI_MEMBER_STATES_BY_YEAR.items() if "VA" in m)
    return (
        year if year in RGGI_MEMBER_STATES_BY_YEAR else max(RGGI_MEMBER_STATES_BY_YEAR)
    )


def projected_price(program: CapAndTradeProgram, iso: str, year: int) -> float:
    """Return the projected forward-year allowance price ($/tCO2).

    Anchors on the last realized clearing price
    (:data:`STATE_CARBON_PRICE_BY_ISO`) and escalates it at the program's
    published price-containment-band rate (:attr:`CapAndTradeProgram.
    escalation_rate`). This is an explicitly-labelled scenario trajectory (a
    floor-band escalator, plan §7), NOT a market-price forecast, and it is
    never tuned to a residual (CLAUDE.md rule 1). Stated in constant
    ``REAL_DOLLAR_BASE_YEAR`` dollars (:func:`_escalate_real`). Returns ``0.0``
    when the ISO has no measured anchor series.
    """
    series = _carbon_price_series(iso, year)
    if not series:
        return 0.0
    last_year = max(series)
    return _escalate_real(
        float(series[last_year]), last_year, year, program.escalation_rate
    )


def named_program_price(
    program: CapAndTradeProgram, iso: str, year: int, path: str
) -> float:
    """Return the named-path projected allowance price ($/tCO2).

    Wires ``ScenarioConfig.carbon_program_price_path`` (P-1D): an explicit
    scenario-matrix alternative to the single default floor-band escalator
    (:func:`projected_price`), documented at
    :data:`~market_sim.config.constants.CARBON_PROGRAM_PRICE_PATH_ESCALATION_MULTIPLIER`.

    * ``"mid"``/``"high"`` reuse :func:`projected_price`'s anchor (last
      measured clearing price) and scale its escalation rate by the named
      multiplier — ``"mid"`` is BYTE-IDENTICAL to the default (``path=None``).
    * ``"low"`` anchors on the program's published regulatory floor
      (:data:`~market_sim.config.constants.CARB_FLOOR_PRICE`, CAISO only) and
      escalates at CPI only. Falls back to ``"mid"`` when no floor series is
      landed for the program (RGGI — no guessing a floor value).

    Returns ``0.0`` when the ISO has no measured anchor series.
    """
    from market_sim.config.constants import (
        CARB_FLOOR_PRICE,
        CARBON_PROGRAM_PRICE_PATH_ESCALATION_MULTIPLIER,
    )

    if path == "low" and program.name == "CARB" and CARB_FLOOR_PRICE:
        last_year = max(CARB_FLOOR_PRICE)
        return _escalate_real(
            float(CARB_FLOOR_PRICE[last_year]), last_year, year, INFLATION_RATE
        )

    multiplier = CARBON_PROGRAM_PRICE_PATH_ESCALATION_MULTIPLIER.get(path, 1.0)
    series = _carbon_price_series(iso, year)
    if not series:
        return 0.0
    last_year = max(series)
    return _escalate_real(
        float(series[last_year]),
        last_year,
        year,
        program.escalation_rate * multiplier,
    )


def resolve_carbon_program(
    config: ScenarioConfig, year: int, zone_names: list[str] | None = None
) -> CarbonProgramResolution | None:
    """Resolve the ISO's active carbon program for ``year``.

    Returns ``None`` when the ISO has no cap-and-trade program (ERCOT/MISO) or
    ``state_carbon_pricing`` is off. Otherwise returns a
    :class:`CarbonProgramResolution` with the per-zone membership and exactly
    one price source:

    * **Row path** — when ``mass_cap_enabled`` is set and a power-sector cap is
      configured for the program/year (:func:`_power_sector_cap`): a
      :class:`MassCapSpec` whose LP dual is the endogenous allowance price.
    * **Adder path** — otherwise: the measured (backcast) or projected
      (forecast) exogenous allowance price, in BOTH modes unconditionally.
      This is *what the program charges*, and nothing else: neither an
      explicit exogenous RFF ``carbon_price_path`` nor a nonzero
      ``config.carbon_price`` is consulted here. Both are composed with this
      adder one level up, in
      :func:`market_sim.policy.carbon.resolved_base_trajectory_price` (the
      federal FLOOR, owner ruling S2 / card D-1) and
      :func:`market_sim.policy.carbon.resolve_carbon_price` (the ``carbon_price``
      replace of precedence (1), owner ruling Q26) respectively — one
      composition point each, rule 19 [R-ONE-MECH].

      *Changed 2026-09-06 (S2):* the forecast branch previously returned a
      **zero** adder whenever a non-default ``carbon_price_path`` was set, so a
      federal path replaced the state program. That made
      ``policy_bundle="tight"`` a carbon-price CUT on every program ISO in
      every horizon year (``FINDING-scn-ws1a-2026-09-05.md`` §0.1). Callers
      that want "the program price" now always get it; callers that want the
      effective price ask :func:`~market_sim.policy.carbon.resolve_carbon_price`.

    Args:
        config: Scenario config supplying ``iso``, ``mode`` and the toggles.
        year: Simulation year.
        zone_names: Optional override of the ISO's model zones. Defaults to
            the static :func:`get_iso_config` topology; callers that have
            already extended the topology with an import/external node at
            runtime (``runner.py``'s ``apply_interchange_topology``, e.g.
            PJM's dynamically-appended external zone) MUST pass that extended
            list — the mass-cap row's per-generator coefficient vector is
            broadcast by ``fleet_arrays.zone_idx``, which indexes into the
            *runtime* zone list, not the static one. Passing the static list
            when the runtime topology is longer under-sizes ``membership``
            and index-errors downstream (the external node then implicitly
            gets 0.0 membership once included, as it should since it is
            outside the capped region — plan §4 leakage).
    """
    program = CAP_AND_TRADE_PROGRAMS.get(config.iso)
    if program is None:
        return None
    if not getattr(config, "state_carbon_pricing", True):
        return None

    if zone_names is None:
        zone_names = get_iso_config(config.iso).zone_names
    membership = _membership(program, zone_names, year)

    # Row path: a genuine power-sector budget is configured for this run.
    if getattr(config, "mass_cap_enabled", False):
        cap_spec = _power_sector_cap(config, program, year, membership)
        if cap_spec is not None:
            return CarbonProgramResolution(membership=membership, cap_spec=cap_spec)

    # Adder path — the faithful RGGI/CARB representation.
    if config.mode == "backcast":
        price = measured_price(config.iso, year)
        if (
            price is None
            and program.price_key is None
            and config.iso == "PJM"
            and getattr(config, "pjm_rggi_allowance_pricing", False)
        ):
            # pjm-146 gated PJM series: the same measured RGGI auction
            # clearing prices as NYISO/NEISO, metric-converted, kept OUT of
            # STATE_CARBON_PRICE_BY_ISO so the default-True
            # state_carbon_pricing flag cannot arm it silently (same-key
            # cache invalidation; promotion path documented at the registry).
            year_price = PJM_RGGI_ALLOWANCE_PRICE_PER_TONNE.get(year)
            price = None if year_price is None else float(year_price)
    else:
        # Forecast: ALWAYS carry the projected program price (the EM-6 seam fix
        # — forecast carbon is not zero for a program ISO), exactly as the
        # backcast branch above always carries the measured one. This function
        # answers ONE question — what the program itself charges — and never
        # the composition question.
        #
        # It USED TO null the price whenever an explicit non-default
        # ``carbon_price_path`` was set, so a named federal RFF path REPLACED
        # the state program. Owner ruling S2 (2026-09-06, card D-1, desk ledger
        # docs/records/misc/scenario-desk-ledger-2026-09.md §2) rules that
        # composition to be a FLOOR instead:
        # ``effective = max(RFF path(year), program trajectory(year))`` on a
        # program ISO, the path alone elsewhere. The ``max`` lives in exactly
        # one place, ``policy.carbon.resolved_base_trajectory_price`` (rule 19
        # [R-ONE-MECH]) — not here and not at any consumer.
        #
        # What the old nulling did, measured before the repair
        # (FINDING-scn-ws1a-2026-09-05.md §0.1): ``policy_bundle="tight"`` —
        # which resolves to the RFF mid path — was a carbon-price CUT of
        # $16-$102/t on CAISO, NYISO and NEISO in every one of the 25 horizon
        # years, because the mid path sits below every program trajectory. The
        # D34 guard could not see it: that guard watches ``carbon_price``, not
        # the path.
        named_path = getattr(config, "carbon_program_price_path", None)
        if named_path is not None:
            price = named_program_price(program, config.iso, year, named_path)
        else:
            price = projected_price(program, config.iso, year)
    return CarbonProgramResolution(
        membership=membership, price_adder=float(price or 0.0)
    )


def _published_power_sector_budget(
    program: CapAndTradeProgram, year: int
) -> float | None:
    """Return the program's published annual budget in **metric tonnes**, or ``None``.

    Sources the cited annual schedules landed in ``constants.py`` and converts
    each to the model's internal metric-tonne emission-rate unit so the value is
    directly comparable to ``emission_rate[g] * P[g,t]``:

    * **CARB** — :data:`CARB_ALLOWANCE_BUDGET` (MMT CO2e; 1 CA GHG allowance = 1
      metric tonne) scaled by ``1e6``. This is the whole-economy cap, so a CAISO
      power-sector row against it is deeply slack (plan §2).
    * **RGGI** — the SUM of the program's own member states' published
      per-state budgets (:data:`RGGI_STATE_CO2_BUDGET`, short tons, converted
      at :data:`SHORT_TON_TO_METRIC_TONNE`) for the states that are actual
      RGGI members in ``year`` (:data:`RGGI_MEMBER_STATES_BY_YEAR` ∩
      ``program.member_states`` — e.g. Virginia's row only counts toward
      PJM's 2023 budget). Falls back to the regional
      :data:`RGGI_STATE_CO2_BUDGET`\\ ``["RGGI"]`` total — a looser over-bound
      — only for years without a per-state breakdown (the 2027-2030
      projections).

    Returns ``None`` when the program has no published budget for ``year``
    (e.g. a holdout-quarantined year, or PJM which carries no budget), leaving
    the row inert and the adder path active.
    """
    if program.name == "CARB":
        mmt = CARB_ALLOWANCE_BUDGET.get(year)
        return None if mmt is None else float(mmt) * 1.0e6
    if program.name == "RGGI":
        member_states = RGGI_MEMBER_STATES_BY_YEAR.get(year)
        if member_states is not None:
            states = [s for s in program.member_states if s in member_states]
            per_state = [
                RGGI_STATE_CO2_BUDGET[s][year]
                for s in states
                if year in RGGI_STATE_CO2_BUDGET.get(s, {})
            ]
            if per_state:
                return sum(per_state) * SHORT_TON_TO_METRIC_TONNE
        short_tons = RGGI_STATE_CO2_BUDGET.get("RGGI", {}).get(year)
        return (
            None
            if short_tons is None
            else float(short_tons) * SHORT_TON_TO_METRIC_TONNE
        )
    return None


def scheduled_power_sector_budget(config: ScenarioConfig, year: int) -> float | None:
    """Return the scenario budget SCHEDULE's tonnage for ``year``, or ``None``.

    Reads ``config.mass_cap_tons_by_year`` — ``{ISO: {year: metric tonnes}}``,
    the SCN-CAP schedule field (owner ruling S12, 2026-09-06; the declining
    ``CAP-STATE-TIGHT`` budget of ``FINDING-scn-ws1a-2026-09-05.md`` §4.2).
    Sparse knots are interpolated **linearly** between years and **edge-held**
    outside them (the last knot holds flat after 2050, the first before it) —
    the same knot convention as ``federal_ces_target_by_year``. YAML / JSON
    round-trips stringify the year keys; they are coerced back so an on-disk
    ``run_config.json`` and the in-memory config resolve identically.

    Returns ``None`` when no schedule is configured or when ``config.iso`` is
    absent from it, so :func:`_power_sector_cap`'s existing scalar → published
    → inert order is untouched for every ISO the schedule does not name.
    Unit-free by construction: the knots are already metric tonnes, directly
    comparable to ``emission_rate[g] * P[g,t]``.
    """
    schedule = getattr(config, "mass_cap_tons_by_year", None)
    if not schedule:
        return None
    knots_raw = schedule.get(config.iso)
    if not knots_raw:
        return None
    knots = {int(k): float(v) for k, v in knots_raw.items()}
    years = np.array(sorted(knots), dtype=float)
    tons = np.array([knots[int(y)] for y in years], dtype=float)
    # np.interp holds the edge values outside [years[0], years[-1]].
    return float(np.interp(float(year), years, tons))


def _power_sector_cap(
    config: ScenarioConfig,
    program: CapAndTradeProgram,
    year: int,
    membership: np.ndarray,
) -> MassCapSpec | None:
    """Return the configured power-sector mass-cap for the row path, or ``None``.

    Sources the annual tonnage budget (metric tonnes CO2) in precedence order:

    1. The scenario budget **schedule** ``config.mass_cap_tons_by_year`` when
       it names ``config.iso`` (:func:`scheduled_power_sector_budget`, SCN-CAP /
       owner ruling S12 — the declining ``CAP-STATE-TIGHT`` budget, linearly
       interpolated between knots and edge-held; metric tonnes).
    2. Otherwise an explicit ``config.mass_cap_tons`` scenario budget when set
       (a bespoke counterfactual cap; taken as-is, already in metric tonnes).
    3. Otherwise the ISO program's **published** budget for ``year``
       (:func:`_published_power_sector_budget`) — the RGGI/CARB schedules landed
       in ``constants.py``, unit-converted to metric tonnes.

    Returns ``None`` when none is available (no schedule entry, no explicit
    budget and no published schedule for the year, e.g. a holdout-quarantined
    year), leaving the row inert and the adder path active. The endogenous
    dual of a row built here is a power-sector, no-bank scenario allowance
    price (plan §2, §8). One composition point for the budget (rule 19
    [R-ONE-MECH]): the schedule ADDS a source ahead of the scalar, it never
    stacks on it.
    """
    cap_tons = scheduled_power_sector_budget(config, year)
    if cap_tons is None:
        cap_tons = getattr(config, "mass_cap_tons", None)
    if cap_tons is None:
        cap_tons = _published_power_sector_budget(program, year)
    if cap_tons is None:
        return None
    label = getattr(config, "mass_cap_program", None) or program.name.lower()
    return MassCapSpec(membership=membership, cap_tons=float(cap_tons), label=label)


# Cache of {iso: {plant_code: state}}, populated on first use per ISO (mirrors
# data.zone_assignment's own per-process eGRID cache).
_PLANT_STATE_CACHE: dict[str, dict[int, str]] = {}


def _plant_state_lookup(iso: str) -> dict[int, str]:
    """Return (and cache) ``{plant_code: state}`` for ``iso`` from EIA-860."""
    cached = _PLANT_STATE_CACHE.get(iso)
    if cached is None:
        from market_sim.data.zone_assignment import plant_state_lookup

        cached = plant_state_lookup(iso)
        _PLANT_STATE_CACHE[iso] = cached
    return cached


def per_generator_membership(
    iso: str,
    year: int,
    zone_membership: np.ndarray,
    fleet_arrays,
    plant_state: "dict[int, str] | None" = None,
) -> np.ndarray:
    """Return the per-generator membership weight ``m[g]``, per-unit where possible.

    Starts from the zone-level broadcast (``zone_membership[fleet_arrays.
    zone_idx]`` — today's approximation, exact for CAISO/NYISO/NEISO where
    membership is uniform, and PJM's fractional fallback for zones the fleet
    representation can't resolve further) and then, for every generator whose
    ``plant_code`` names a real physical plant (``plant_code > 0``), overrides
    it with the EXACT membership test against that plant's own state: 1.0 if
    the state is a program member in ``year``
    (:data:`RGGI_MEMBER_STATES_BY_YEAR` for RGGI; ``program.member_states`` for
    CARB, which is static), else 0.0. A unit with no resolvable state (missing
    from the EIA-860 plant file) or a synthetic aggregate unit (``plant_code
    <= 0`` — a legacy equal-width heat-rate bin spanning many plants/states)
    keeps the zone-level fallback (plan §5, §9.6).

    Args:
        iso: Model ISO name.
        year: Simulation year (selects the RGGI member-state set).
        zone_membership: The :class:`MassCapSpec`/adder-path ``m_zone``
            vector (len ``n_zones``) to broadcast as the fallback.
        fleet_arrays: The scenario's ``FleetArrays`` (needs ``zone_idx`` and
            ``plant_code``).
        plant_state: Optional injected ``{plant_code: state}`` map (for
            tests); defaults to the real EIA-860-backed, per-ISO-cached
            lookup (:func:`market_sim.data.zone_assignment.plant_state_lookup`).

    Returns:
        Per-generator membership array, shape ``(n_gen,)``.
    """
    baseline = np.asarray(zone_membership, dtype=float)[fleet_arrays.zone_idx]
    program = CAP_AND_TRADE_PROGRAMS.get(iso)
    if program is None or not program.member_states:
        return baseline

    lookup = _plant_state_lookup(iso) if plant_state is None else plant_state
    if not lookup:
        return baseline

    member_states = (
        rggi_member_states(year)
        if program.name == "RGGI"
        else frozenset(program.member_states)
    )

    out = baseline.copy()
    codes = np.asarray(fleet_arrays.plant_code, dtype=int)
    for i, code in enumerate(codes):
        if code <= 0:
            continue
        state = lookup.get(int(code))
        if state is None:
            continue
        out[i] = 1.0 if state in member_states else 0.0
    return out


def carbon_mc_column(
    config: ScenarioConfig,
    iso: str,
    year: int,
    carbon_price: float,
    fleet_arrays,
    zone_names: list[str],
    plant_state: "dict[int, str] | None" = None,
) -> "float | np.ndarray":
    """Return what ``assemble_mc`` should see for carbon: the scalar, or the column.

    The partial-footprint carbon program seam (pjm-146), lifted VERBATIM from the
    backcast orchestrator (``scripts/run_calibration.py`` "Partial-footprint
    carbon program" block) so the forecast orchestrator's ``assemble_mc`` call
    carries the same gate and the same arithmetic (SCN-WS1a, plan §2.1 G-C3 —
    before this the column existed on the backcast path only, so PJM's partial
    RGGI footprint would have been priced ISO-wide the day a forecast carbon
    price on PJM turned non-zero). The gate, in order, exactly as the backcast:

    1. ``carbon_price`` is falsy (``0.0``) → the scalar is returned unchanged.
    2. The ISO has no registered program, or its program maps membership
       uniformly (``program.zone_share is None`` — CAISO/NYISO/NEISO, whose
       membership is 1.0 on every load zone so the scalar IS exact; ERCOT/MISO
       have no program at all) → the scalar is returned unchanged, THE SAME
       OBJECT, so ``assemble_mc`` receives byte-for-byte the argument it
       received before this seam existed (rule 25 lane isolation; the
       ``TestCarbonMcColumn`` byte-identity test pins it).
    3. Otherwise (today only PJM's RGGI footprint) and only when the resolved
       program adder is nonzero: the per-generator column
       ``m[g] × price_adder`` — ``m[g]`` the exact per-plant EIA-860 state test
       against the year's member set, with the committed ``PJM_RGGI_ZONE_SHARE``
       fallback for synthetic rows (:func:`per_generator_membership`).

    **Forecast composition.** A forecast can also carry a federal component,
    which every plant pays whether or not its state is a RGGI member. The owner's
    floor ruling (S2) is applied per plant: a member pays
    ``max(federal path, program)``, a non-member the path alone, and
    ``carbon_price_delta`` is added to both; a ``carbon_price`` override replaces
    the whole trajectory for every plant, so the scalar is returned. With no
    federal component this is ``m[g] × price_adder``, as in a backcast.

    In a backcast the column is built from the RESOLUTION's ``price_adder`` (the program
    adder alone), not from ``carbon_price`` (which may also carry a scalar
    override or ``carbon_price_delta``): this is the backcast's construction,
    kept identical here rather than re-decided.

    Args:
        config: Scenario config (``iso``, ``mode``, the carbon toggles).
        iso: Model ISO name.
        year: Simulation year.
        carbon_price: The resolved ISO-wide scalar
            (:func:`market_sim.policy.carbon.resolve_carbon_price`).
        fleet_arrays: The year's ``FleetArrays`` (``zone_idx``, ``plant_code``).
        zone_names: The RUNTIME zone list (interchange-extended), which
            ``fleet_arrays.zone_idx`` indexes.
        plant_state: Optional injected ``{plant_code: state}`` map (tests).

    Returns:
        ``carbon_price`` itself (the identical object) on the scalar path, or
        the ``(n_gen,)`` membership-weighted column on the partial-footprint
        path.
    """
    if not carbon_price:
        return carbon_price
    program = CAP_AND_TRADE_PROGRAMS.get(iso)
    if program is None or program.zone_share is None:
        return carbon_price
    resolution = resolve_carbon_program(config, year, zone_names=zone_names)
    if resolution is None or not resolution.price_adder:
        return carbon_price
    adder = float(resolution.price_adder)
    forecast = config.mode != "backcast"
    if forecast and config.carbon_price != 0:
        return carbon_price
    member = per_generator_membership(
        iso, year, resolution.membership, fleet_arrays, plant_state=plant_state
    )
    if not forecast:
        return member * adder
    from market_sim.policy.carbon import footprint_wide_carbon_price, rff_path_price

    path = rff_path_price(config.carbon_price_path, year)
    return footprint_wide_carbon_price(config, year) + member * max(adder - path, 0.0)
