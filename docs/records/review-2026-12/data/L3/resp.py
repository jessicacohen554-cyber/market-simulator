import json,gzip,base64,re,glob,os
import numpy as np, pyarrow.parquet as pq
R='frontend/data/backcast/'
iso_of={'caiso':'CAISO','l1-coal':'ERCOT','neiso':'NEISO','nyiso':'NYISO','miso':'MISO','pjm':'PJM','soco':'SOCO','spp':'SPP','nwpp':'NWPP'}
coal=lambda d:sum(v for k,v in d.items() if k.startswith('COAL'))
gas=lambda d:sum(v for k,v in d.items() if k in('CC_REGULAR','CC_CHP','CT_PEAKER','CT_CHP','ST_GAS','ST_CHP','CC_INTERMEDIATE','CT_INTERMEDIATE','ST_GAS_INTERMEDIATE'))
allr=[]
for f in sorted(glob.glob(R+'runs/*.js')):
    iso=[v for k,v in iso_of.items() if k in f][0]
    b=re.search(r'runGz\["[^"]+"\]="([^"]+)"',open(f).read()).group(1)
    p=json.loads(gzip.decompress(base64.b64decode(b)))['years']
    rows=[]
    for y in sorted(p):
        a=json.load(gzip.open(f'{R}bench/{iso}/{y}.json.gz'))['bench']
        m=p[y]
        rows.append((int(y),coal(m['gmModel']),coal(a['classFull']),gas(m['gmModel']),gas(a['classFull']),m['co2']['model'],a['co2']['egrid']))
    print('==',iso); 
    for r in rows: print('  ',r[0],'coal m/a %.1f/%.1f  gas %.1f/%.1f  co2 %.1f/%.1f (%+.1f%%) totfossil err %+.1f'%(*r[1:],100*(r[5]/r[6]-1),r[1]+r[3]-r[2]-r[4]))
    A=np.array(rows)
    dm=np.diff(A[:,5]);da=np.diff(A[:,6]);
    ms=A[:,1]/(A[:,1]+A[:,3]);as_=A[:,2]/(A[:,2]+A[:,4])
    err=A[:,5]/A[:,6]-1
    # persistence: this year's actual fossil total, last year's actual mix-intensity
    pers=(A[:-1,6]/(A[:-1,2]+A[:-1,4]))*(A[1:,2]+A[1:,4])/A[1:,6]-1
    print('   MAE co2 model(all) %.1f%% model(yrs2+) %.1f%% persistence-intensity|actual fossil TWh %.1f%% ; plain persistence of CO2 %.1f%%'%(100*abs(err).mean(),100*abs(err[1:]).mean(),100*abs(pers).mean(),100*abs(A[:-1,6]/A[1:,6]-1).mean()))
    print('   YoY dCO2 model',np.round(dm,1),'actual',np.round(da,1))
    print('   coal share m',np.round(100*ms,1),'a',np.round(100*as_,1), 'YoY slope %.2f'%(np.dot(np.diff(ms),np.diff(as_))/np.dot(np.diff(as_),np.diff(as_))), 'corr %.2f'%np.corrcoef(np.diff(ms),np.diff(as_))[0,1])
