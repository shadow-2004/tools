import json,urllib.request,math,sys,glob
from concurrent.futures import ThreadPoolExecutor
U='https://maps.googleapis.com/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/GetMetadata'
def meta(pid):
    body=json.dumps([["apiv3",None,None,None,"US",None,None,None,None,None,[[0]]],["en","US"],[[[2,pid]]],[[1,2,3,4,8,6]]]).encode()
    for _ in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(U,data=body,headers={'Content-Type':'application/json+protobuf','x-user-agent':'grpc-web-javascript/0.1'}),timeout=20).read())[1][0]
        except Exception: pass
def D(a,b): return math.hypot((a[0]-b[0])*111000,(a[1]-b[1])*79000)
def cell(ll): return (int(ll[0]*111000/40),int(ll[1]*79000/40))
BB=(44.54,44.84,26.33,26.97)
def inb(q): return BB[0]<q[0]<BB[1] and BB[2]<q[1]<BB[3]
grid=json.load(open('grid.json'))
known={}; hashc=set()
for f in glob.glob('da_*.json'):
    vil=f[3:-5].replace('_',' ')
    pts=[r['ll'] for r in grid if r['addr'] and r['addr'][-1][0].split(',')[0]==vil]
    c=(sum(a for a,b in pts)/len(pts),sum(b for a,b in pts)/len(pts)) if pts else None
    for k,v in json.load(open(f)).items():
        known[k]=v; hashc.add(cell(v['ll']))
        if c and D(v['ll'],c)>2300: v['_edge']=1
seeds=[k for k,v in known.items() if v.get('_edge')]
print('known',len(known),'seeds',len(seeds),flush=True)
allp={}; fhash=set(); frontier=seeds[:]; n=0
while frontier and n<int(sys.argv[2]):
    b=frontier[:48]; frontier=frontier[48:]
    with ThreadPoolExecutor(48) as ex: res=list(ex.map(meta,b))
    for pid,d in zip(b,res):
        if not d: continue
        try:
            date=d[6][7]; ll=d[5][0][1][0][2:4]
            if not date or date[0]!=2023 or date[1] not in (4,5): continue
            if cell(ll) in fhash: continue
            fhash.add(cell(ll)); n+=1
            hidx=set()
            try:
                for h in d[5][0][8]: hidx.add(h[0])
            except Exception: pass
            for i,nd in enumerate(d[5][0][3][0]):
                if i in hidx: continue
                q=(nd[2][0][2],nd[2][0][3]); p=nd[0][1]
                if not inb(q): continue
                new = cell(q) not in hashc
                if new and p not in allp: allp[p]=dict(v='corr',ll=list(q),date=date)
                if new and cell(q) not in fhash: frontier.append(p)
        except Exception: pass
    if n%500<48: print('fetched',n,'new',len(allp),'frontier',len(frontier),flush=True)
json.dump(allp,open(sys.argv[1],'w'))
print('DONE corridor',n,len(allp),flush=True)
