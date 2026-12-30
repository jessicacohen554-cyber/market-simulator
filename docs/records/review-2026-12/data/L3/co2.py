import json,gzip,base64,re,glob
reg={'CAISO':'closeout_caiso_w1_a2_span'}
out={}
for f in sorted(glob.glob('frontend/data/backcast/runs/*.js')):
    s=open(f).read()
    b=re.search(r'runGz\["[^"]+"\]="([^"]+)"',s).group(1)
    p=json.loads(gzip.decompress(base64.b64decode(b)))
    out[f]=p
p=out[f]
print(p.keys())
def sh(o,d=0):
    if isinstance(o,dict):
        for k,v in list(o.items())[:25]:
            print(' '*d,k,type(v).__name__, '' if isinstance(v,(dict,list,str)) else v)
            if d<4: sh(v,d+2)
sh(p)
