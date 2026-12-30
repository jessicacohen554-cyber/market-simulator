import json,gzip,base64,re,glob,sys
import numpy as np
sys.path.insert(0,'src')
from market_sim.data import egrid
R='frontend/data/backcast/'
iso_of={'caiso':'CAISO','l1-coal':'ERCOT','neiso':'NEISO','nyiso':'NYISO','miso':'MISO','pjm':'PJM','soco':'SOCO','spp':'SPP','nwpp':'NWPP'}
for f in sorted(glob.glob(R+'runs/*.js')):
    iso=[v for k,v in iso_of.items() if k in f][0]
    P=json.loads(gzip.decompress(base64.b64decode(re.search(r'runGz\["[^"]+"\]="([^"]+)"',open(f).read()).group(1))))['years']
    for y in sorted(P):
        B=json.load(gzip.open(f'{R}bench/{iso}/{y}.json.gz'))['bench']['plants']; M=P[y]['plants']
        try: rate=egrid.fossil_co2_rate_map(int(y))
        except Exception as e: rate={}; 
        S={}; cm=ca=0;
        for k in set(B)&set(M):
            g=B[k]['group']; fam='coal' if g.startswith('COAL') else 'gas'
            a=B[k].get('e_ann') or 0; 
            if y=='2025': a=B[k].get('c_ann') or a
            m=M[k].get('m_ann') or 0
            s=S.setdefault(fam,[0,0,0,0]); s[0]+=m; s[1]+=a; s[2]+=abs(m-a); s[3]+=1
            r=rate.get(int(k.split(':')[0]))
            if r and r<3000: cm+=m*r/1000; ca+=a*r/1000
        mmon=amon=None
        print(iso,y,{k:'m%.0f a%.0f n%d plantWAPE %.0f%%'%(v[0],v[1],v[3],100*v[2]/v[1] if v[1] else 0) for k,v in S.items()}, 'plant-rate CO2 m/a %.1f/%.1f %+.1f%%'%(cm,ca,100*(cm/ca-1)) if ca else 'no rates')
