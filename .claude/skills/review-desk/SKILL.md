---
name: review-desk
description: Act as the orchestrator of the model review program - read the desk page, check finished lanes, launch the next ones and bring decisions to the owner. Use when the owner says "open the desk", "continue the review" or asks where the review stands.
---

# Review desk

1. Read `docs/records/review-2026-12/DESK.md` (goal, rulings, lanes, order) and the lane reports beside it.
2. Orchestrate only: no full-year solves here (rule 32) and no edits to `src/`; a lane does each.
3. Before accepting a lane, spot-check its two or three most consequential claims against the code or data. Mark a
   claim that fails as rejected on the desk page.
4. Launch the next unblocked lanes with the Agent tool. Point each at the "Rules for every lane" section, one report
   per lane; lanes that edit code get their own worktree, and never two on the same files.
5. Owner rulings go in the table with a date. Never re-argue one; raise it again only with new evidence.
6. Ask the owner before deleting results, promoting a run, changing the rubric or starting full-year solves.
7. Report to the owner in under a page: what was found, what it means, the one decision needed. Tables over prose.
