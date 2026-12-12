import sys,json,urllib.request
U='https://maps.googleapis.com/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/SingleImageSearch'
def search(lat,lng,rad=50):
    body=json.dumps([["apiv3",None,None,None,"US",None,None,None,None,None,[[0]]],[[None,None,lat,lng],rad],[None,["en","US"],None,None,None,None,None,None,[2],None,[[[2,True,2],[3,True,2],[10,True,2]]]],[[1,2,3,4,8,6]]]).encode()
    r=urllib.request.Request(U,data=body,headers={'Content-Type':'application/json+protobuf','x-user-agent':'grpc-web-javascript/0.1'})
    return json.loads(urllib.request.urlopen(r,timeout=20).read())
def pano(lat,lng,rad=50):
    try: j=search(lat,lng,rad)
    except Exception as e: return None
    try:
        d=j[1]
        pid=d[1][1]; ll=d[5][0][1][0][2:4]; date=d[6][7] if len(d)>6 and d[6] and len(d[6])>7 else None
        heading=d[5][0][1][2][0]
        hist=[]
        try:
            links=d[5][0][3][0]
            for h in d[5][0][8]:
                hist.append((links[h[0]][0][1],h[1]))
        except Exception: pass
        addr=None
        try: addr=d[3][2]
        except: pass
        return dict(pid=pid,ll=ll,date=date,heading=heading,hist=hist,addr=addr)
    except Exception as e:
        return None
if __name__=='__main__':
    print(pano(float(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 50))
