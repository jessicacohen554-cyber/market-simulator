import json,re,numpy as np,pandas as pd
isos="ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split()
hh=pd.read_csv('data/raw/gas-prices/henry_hub_monthly.csv'); print(hh.columns.tolist())
dc=hh.columns[0]; vc=[c for c in hh.columns if hh[c].dtype==float][0]
yr=hh[dc].astype(str).str.extract(r'(\d{4})')[0].astype(int); H=hh.groupby(yr)[vc].mean()
print(H.loc[2019:2025].round(2).to_dict())
def load(i):
    t=open(f'frontend/data/backcast/status/{i}.js').read()
    return json.loads(re.search(r'statusParts\["%s"\]=(.*?);?\s*$'%i,t,re.S).group(1).rstrip().rstrip(';'))['keeper']
allc=[];allp=[]
for i in isos:
    k=load(i)
    c={r['year']:(r['model'],r['actual']) for r in k['reported'].get('co2',{}).get('records',[]) if r['actual']}
    p={r['year']:(r['model'],r['actual']) for r in k['criteria']['price_mean']['records'] if r['key'] is None and r['actual']}
    e={y:100*(m/a-1) for y,(m,a) in c.items()}
    n={y:100*(c[y-1][1]/a-1) for y,(m,a) in c.items() if y-1 in c}
    print(i,'CO2 err%',{y:round(v,1) for y,v in e.items()},'| persistence',{y:round(v,1) for y,v in n.items()})
    # yoy change skill
    dm=[(y,c[y][0]-c[y-1][0],c[y][1]-c[y-1][1],c[y][1]) for y in c if y-1 in c]
    print('    dCO2 model/actual Mt',[(y,round(a,1),round(b,1)) for y,a,b,_ in dm])
    for y in n: allc.append((i,y,abs(e[y]),abs(n[y]),dm and [x for x in dm if x[0]==y][0]))
    for y,(m,a) in p.items():
        o=[z for z in p if z!=y]
        X=np.array([[1,H[z]] for z in o]); b=np.linalg.lstsq(X,np.array([p[z][1] for z in o]),rcond=None)[0]
        k1=sum(H[z]*p[z][1] for z in o)/sum(H[z]**2 for z in o)
        allp.append((i,y,abs(m/a-1)*100,abs((b[0]+b[1]*H[y])/a-1)*100,abs(k1*H[y]/a-1)*100))
C=pd.DataFrame(allc,columns='iso y model persist d'.split()); print(C[['model','persist']].describe().round(1)); print(C.groupby('iso')[['model','persist']].mean().round(1))
dm=np.array([x[1] for x in C.d]);da=np.array([x[2] for x in C.d]);lv=np.array([x[3] for x in C.d])
print('YoY dCO2: r=%.2f sign agree=%d/%d  r(pct)=%.2f'%(np.corrcoef(dm,da)[0,1],(np.sign(dm)==np.sign(da)).sum(),len(dm),np.corrcoef(dm/lv,da/lv)[0,1]))
P=pd.DataFrame(allp,columns='iso y model gas_ols_loo gas_ratio_loo'.split());print(P.drop(columns='y').groupby('iso').mean().round(1));print(P[['model','gas_ols_loo','gas_ratio_loo']].agg(['mean','median']).round(1)); 
Q=P[~((P.iso=='ERCOT')&(P.y==2021))]; print('ex ERCOT21',Q[['model','gas_ols_loo','gas_ratio_loo']].agg(['mean','median']).round(1))
