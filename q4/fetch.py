import json,urllib.request,io,os,sys
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
def tile(pid,x,y,z=2):
    u=f"https://streetviewpixels-pa.googleapis.com/v1/tile?cb_client=apiv3&panoid={pid}&x={x}&y={y}&zoom={z}&nbt=1&fover=2"
    return Image.open(io.BytesIO(urllib.request.urlopen(u,timeout=20).read()))
def pano(pid):
    fn=f"tiles/{pid}.jpg"
    if os.path.exists(fn): return Image.open(fn)
    im=Image.new('RGB',(2048,1024))
    for x in range(4):
        for y in range(2):
            try: im.paste(tile(pid,x,y),(x*512,y*512))
            except Exception: pass
    im=im.crop((0,0,2048,1024)); im.save(fn); return im
def views(pid):
    im=pano(pid); W=im.width
    # center = car heading; take forward(center) and backward(edges)
    def crop(cx):
        w=int(W*100/360); x0=int(cx-w/2)
        big=Image.new('RGB',(W*2,im.height)); big.paste(im,(0,0)); big.paste(im,(W,0))
        return big.crop((x0%W,int(im.height*0.25),x0%W+w,int(im.height*0.7)))
    return crop(W/2),crop(0 if True else 0)
if __name__=='__main__':
    s=json.load(open(sys.argv[1]))
    with ThreadPoolExecutor(16) as ex: list(ex.map(pano,list(s)))
