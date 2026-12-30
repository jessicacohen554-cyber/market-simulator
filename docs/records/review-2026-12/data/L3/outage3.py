import pandas as pd,numpy as np,glob
b='data/raw/campd-unit-outages'
def merged(files):
    d=pd.concat([pd.read_csv(f) for f in files]); d['s']=pd.to_datetime(d.outage_start,errors='coerce'); d['e']=pd.to_datetime(d.outage_end,errors='coerce')
    d=d.dropna(subset=['s','e']).sort_values(['facility_id','unit_id','s'])
    rows=[]
    for k,g in d.groupby(['facility_id','unit_id']):
        cs=ce=None
        for s,e,c,pg in zip(g.s,g.e,g.unit_capacity_mw,g.plant_group):
            if cs is None: cs,ce,cc,p=s,e,c,pg
            elif s<=ce+pd.Timedelta(days=1): ce=max(ce,e)
            else: rows.append((*k,cs,ce,cc,p,False)); cs,ce,cc,p=s,e,c,pg
        last=(ce.month==12 and ce.day==31)
        rows.append((*k,cs,ce,cc,p,last))
    return pd.DataFrame(rows,columns=['fac','unit','s','e','mw','pg','terminal'])
def avg(d,y,sub=None):
    a,b_=pd.Timestamp(y,1,1),pd.Timestamp(y+1,1,1)
    x=((np.minimum(d.e+pd.Timedelta(days=1),b_)-np.maximum(d.s,a))/pd.Timedelta(days=1)).clip(lower=0)
    return (x*d.mw).sum()/365e3
sets={'PJM':[b+'-rederive-peakerkeep-exitfix-unitfuel-PJM.csv',b+'-short-rederive-PJM.csv',b+'-shortgas-PJM.csv'],
'MISO':[b+'-unitroute-MISO.csv',b+'-short-MISO.csv',b+'-shortgas-MISO.csv'],'SPP':[b+'-netloadmask-SPP.csv',b+'-short-netloadmask-SPP.csv'],'ERCOT':[b+'-hourgrain.csv',b+'-short-hourgrain.csv',b+'-shortgas-hourgrain.csv']}
o=pd.concat([pd.read_csv(f) for f in sorted(glob.glob('data/raw/pjm-outages/by-year/*.csv'))]); o=o[o.region.str.contains('RTO')&(o.lead_days==0)]; o['y']=o.forecast_date.str[:4].astype(int); pub=o.groupby('y').total_outages_mw.mean()/1e3
for iso,f in sets.items():
    m=merged(f); m['dur']=(m.e-m.s).dt.days+1; c=m.pg.astype(str).str.startswith('COAL')
    for y in range(2019,2026):
        r=m[~m.terminal]; rc=r[r.pg.astype(str).str.startswith('COAL')]
        cap=m[c&((m.s.dt.year<=y)&(m.e.dt.year>=y))]
        # capacity: coal units not terminal-out all year
        ids=m[c].drop_duplicates(['fac','unit']); dead=m[c&m.terminal&(m.s<=pd.Timestamp(y,1,1))][['fac','unit']]
        capc=ids.merge(dead,how='left',indicator=True); capc=capc[capc._merge=='left_only'].mw.sum()/1e3
        print(iso,y,'excl terminal: all %.1f coal %.1f = %.0f%% of %.0f GW coal; coal from windows>=60d %.1f, >=30d %.1f'%(avg(r,y),avg(rc,y),100*avg(rc,y)/capc,capc,avg(rc[rc.dur>=60],y),avg(rc[rc.dur>=30],y)), ('published all-fuel %.1f'%pub.get(y)) if iso=='PJM' else '')
print('---- SPP')
s=pd.read_csv('data/raw/spp-gen-outage/spp_capacity_gen_outage_hourly.csv'); s['t']=pd.to_datetime(s['Market Hour']); s['y']=s.t.dt.year
g=s.groupby('y')[['Coal MW','Natural Gas MW','Outaged MW']].mean()/1e3
m=merged(sets['SPP']);
for y in range(2019,2026):
    r=m[~m.terminal]; print(y,'published coal %.1f gas %.1f | windows coal %.1f gas %.1f'%(g.loc[y,'Coal MW'],g.loc[y,'Natural Gas MW'],avg(r[r.pg.str.startswith('COAL')],y),avg(r[~r.pg.str.startswith('COAL')],y)))
