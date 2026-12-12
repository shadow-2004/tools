import json,urllib.request,math,sys,glob,collections
from concurrent.futures import ThreadPoolExecutor
U='https://maps.googleapis.com/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/GetMetadata'
def meta(pid):
    body=json.dumps([["apiv3",None,None,None,"US",None,None,None,None,None,[[0]]],["en","US"],[[[2,pid]]],[[1,2,3,4,8,6]]]).encode()
    for _ in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(U,data=body,headers={'Content-Type':'application/json+protobuf','x-user-agent':'grpc-web-javascript/0.1'}),timeout=20).read())[1][0]
        except Exception: pass
def D(a,b): return math.hypot((a[0]-b[0])*111000,(a[1]-b[1])*79000)
def OK(d): return d[0]<2023 and d[1] in (4,5,6)
vil=sys.argv[1]; R=float(sys.argv[3]) if len(sys.argv)>3 else 2500
grid=json.load(open('grid.json'))
pts=[r['ll'] for r in grid if r['addr'] and r['addr'][-1][0].split(',')[0]==vil]
c=(sum(a for a,b in pts)/len(pts),sum(b for a,b in pts)/len(pts))
seeds=[]
for f in glob.glob('*.json'):
    try: d=json.load(open(f))
    except: continue
    if not isinstance(d,dict): continue
    for k,v in d.items():
        if isinstance(v,dict) and 'll' in v and D(v['ll'],c)<R:
            if v.get('date') and OK(v['date']): seeds.append(k)
            for h in (v.get('hist') or []):
                if OK(h[1]): seeds.append(h[0])
for r in grid:
    if r.get('ll') and D(r['ll'],c)<R:
        if r.get('date') and OK(r['date']): seeds.append(r['pid'])
        for h in (r.get('hist') or []):
            if OK(h[1]): seeds.append(h[0])
seeds=list(dict.fromkeys(seeds))
allp={}; fetched=[]; frontier=seeds[:]
while frontier and len(fetched)<1500:
    b=frontier[:48]; frontier=frontier[48:]
    with ThreadPoolExecutor(48) as ex: res=list(ex.map(meta,b))
    for pid,d in zip(b,res):
        if not d: continue
        try:
            date=d[6][7]; ll=d[5][0][1][0][2:4]; hd=d[5][0][1][2][0]
            if not date or not OK(date): continue
            if any(D(ll,q)<25 for q in fetched): continue
            fetched.append(ll)
            hidx=set()
            try:
                for h in d[5][0][8]: hidx.add(h[0])
            except Exception: pass
            for i,n in enumerate(d[5][0][3][0]):
                if i in hidx: continue
                q=(n[2][0][2],n[2][0][3])
                if D(q,c)>R: continue
                if n[0][1] not in allp: allp[n[0][1]]=dict(v=vil,ll=list(q),h=n[2][2][0] if len(n[2])>2 else 0,date=date,road='')
                if all(D(q,f)>=60 for f in fetched[-400:]) : frontier.append(n[0][1])
        except Exception as e: pass
json.dump(allp,open(sys.argv[2],'w'),ensure_ascii=False)
print(vil,len(seeds),len(fetched),len(allp),flush=True)
