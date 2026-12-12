import cv2,numpy as np,json,sys,os,io,urllib.request
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
T=cv2.imread('/root/.claude/uploads/7f4b97c4-60b6-5992-9d40-4b837f5ec0a4/0a1d896f-image.png',0)
S=0.3; T=T[int(T.shape[0]*0.5):]; T=cv2.resize(T,(int(T.shape[1]*S),int(T.shape[0]*S)))
sift=cv2.SIFT_create(1500); kt,dt=sift.detectAndCompute(T,None)
def z1(pid):
    fn=f'z1/{pid}.jpg'
    if os.path.exists(fn): return cv2.imread(fn,0)
    im=Image.new('RGB',(1024,512))
    for x in range(2):
        u=f"https://streetviewpixels-pa.googleapis.com/v1/tile?cb_client=apiv3&panoid={pid}&x={x}&y=0&zoom=1&nbt=1&fover=2"
        for _ in range(3):
            try: im.paste(Image.open(io.BytesIO(urllib.request.urlopen(u,timeout=20).read())),(x*512,0)); break
            except Exception: pass
    im.save(fn); return cv2.cvtColor(np.array(im),cv2.COLOR_RGB2GRAY)
def score(pid):
    try:
        g=z1(pid)[200:420]; g=np.hstack([g,g[:,:350]])
        kp,dp=sift.detectAndCompute(g,None)
        if dp is None: return pid,0
        m=cv2.BFMatcher().knnMatch(dt,dp,k=2); good=[a for a,b in (x for x in m if len(x)==2) if a.distance<0.8*b.distance]
        if len(good)<6: return pid,0
        src=np.float32([kt[a.queryIdx].pt for a in good]);dst=np.float32([kp[a.trainIdx].pt for a in good])
        H,mk=cv2.findHomography(src,dst,cv2.RANSAC,4.0)
        return pid,int(mk.sum()) if mk is not None else 0
    except Exception: return pid,0
s=json.load(open(sys.argv[1]))
import glob
done={}
for f in glob.glob('*.fs'):
    if f==sys.argv[1]+'.fs': continue
    try:
        for p,v in json.load(open(f)): done[p]=v
    except Exception: pass
todo=[p for p in s if p not in done]
with ThreadPoolExecutor(8) as ex: res=list(ex.map(score,todo))
res+=[(p,done[p]) for p in s if p in done]
res.sort(key=lambda x:-x[1]); json.dump(res,open(sys.argv[1]+'.fs','w'))
for pid,sc in res[:3]: print(sc,pid,s[pid]['v'],s[pid]['ll'],flush=True)
