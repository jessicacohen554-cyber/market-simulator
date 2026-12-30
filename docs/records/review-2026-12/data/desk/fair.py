"""Fair test: baseline knows actual fossil generation; only fuel split is guessed (last year's shares).
Score = Mt CO2 implied by class-volume errors using fixed class intensities (same for both)."""
import json,re,numpy as np,pandas as pd
isos="ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split()
EF={'COAL':0.98,'CC':0.39,'CT':0.60,'ST':0.62,'OTHER':0.8}
ef=lambda k:next(v for p,v in EF.items() if k.startswith(p))
rows=[];act={}
for i in isos:
    k=json.loads(re.search(r'statusParts\["%s"\]=(.*?);?\s*$'%i,open(f'frontend/data/backcast/status/{i}.js').read(),re.S).group(1).rstrip().rstrip(';'))['keeper']
    act[i]={r['year']:(r['model'],r['actual']) for r in k['reported']['co2']['records']}
    M={};A={}
    for r in k['criteria']['fuelmix']['records']:
        if isinstance(r['model'],(int,float)) and isinstance(r['actual'],(int,float)) and r['key'].startswith(tuple(EF)):
            M.setdefault(r['year'],{})[r['key']]=r['model'];A.setdefault(r['year'],{})[r['key']]=r['actual']
    for y in sorted(A):
        if y-1 not in A: continue
        ks=set(A[y])&set(A[y-1]); 
        if sum(A[y][c] for c in ks)<.9*sum(A[y].values()): continue
        T=sum(A[y][c] for c in ks); L=sum(A[y-1][c] for c in ks); Tm=sum(M[y][c] for c in ks)
        e_a=sum(A[y][c]*ef(c) for c in ks)
        base=sum(A[y-1][c]/L*T*ef(c) for c in ks); mod=sum(M[y][c]*ef(c) for c in ks); mods=mod*T/Tm
        coal=lambda D:100*sum(v for c,v in D.items() if c in ks and c.startswith('COAL'))/sum(D[c] for c in ks)
        rows.append((i,y,100*(mod/e_a-1),100*(mods/e_a-1),100*(base/e_a-1),coal(M[y])-coal(A[y]),coal(A[y-1])-coal(A[y])))
D=pd.DataFrame(rows,columns='iso y model model_volnorm lastyr_split coalpp_model coalpp_last'.split())
a=D.copy(); a.iloc[:,2:]=a.iloc[:,2:].abs()
print(a.drop(columns='y').groupby('iso').mean().round(1)); print(a.iloc[:,2:].agg(['mean','median']).round(1)); print('n',len(D), 'model beats split baseline:',(a.model<a.lastyr_split).sum(), 'volnorm:',(a.model_volnorm<a.lastyr_split).sum())
print('coal-share change r', np.corrcoef(D.coalpp_model-D.coalpp_last,-D.coalpp_last)[0,1].round(2))
hc={'PJM':{2023:(274.7,407.1),2024:(276.9,420.6),2025:(320.3,448.7)},'CAISO':{2023:(36.3,26.1),2024:(36.6,22.6),2025:(35.7,18.7)},'NYISO':{2023:(25.9,29.4),2024:(27.2,31.5),2025:(22.7,33.3)},'ERCOT':{2023:(166.8,191.4),2024:(161.4,191.3),2025:(190.2,193.6)},'MISO':{2023:(314.5,288.9),2024:(296.0,282.0),2025:(353.8,301.4)}}
print('ISO yr | hindcast model | hindcast actual | backcast actual | err as published | err vs backcast actual')
for i,d in hc.items():
    for y,(m,x) in d.items(): b=act[i][y][1]; print(i,y,m,x,b,f'{100*(m/x-1):+.0f}%',f'{100*(m/b-1):+.0f}%')
