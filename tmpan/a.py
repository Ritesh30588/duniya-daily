"""Temporary, read-only: public posts of a reference page and our own posts' numbers. GET requests only."""
import json, os, urllib.parse, urllib.request, urllib.error, io
T=os.environ["IG_ACCESS_TOKEN"]; U=os.environ.get("IG_USER_ID") or "17841469230658306"
B=f"https://{os.environ.get('IG_API_HOST') or 'graph.facebook.com'}/v25.0/"
def get(p,**k):
    k["access_token"]=T
    try:
        with urllib.request.urlopen(B+p+"?"+urllib.parse.urlencode(k),timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e: return {"ERR":e.read().decode(errors="replace").replace(T,"***")[:600]}
    except Exception as e: return {"ERR":type(e).__name__}
out={"perms":get("me/permissions")}
F="id,caption,comments_count,like_count,media_product_type,media_type,media_url,permalink,timestamp"
OPTS=[F+",thumbnail_url,view_count",F+",view_count",F,"id,caption,comments_count,like_count,media_type,permalink,timestamp"]
def disc(name,pages):
    res={"media":[],"errs":[]};cur="";opts=list(OPTS)
    for i in range(pages):
        d={"ERR":"none"}
        while opts:
            d=get(U,fields=f"business_discovery.username({name}){{username,name,biography,website,followers_count,follows_count,media_count,media{cur}.limit(50){{{opts[0]}}}}}")
            if "ERR" not in d: break
            res["errs"].append(d["ERR"])
            if i: break
            opts.pop(0)
        if "ERR" in d or "business_discovery" not in d: break
        d=d["business_discovery"]; m=d.pop("media",{})
        for k,v in d.items(): res[k]=v
        res["media"]+=m.get("data",[])
        a=m.get("paging",{}).get("cursors",{}).get("after")
        if not a: break
        cur=f".after({a})"
    return res
out["info"]=disc("theinfomance",6)
out["me"]=get(U,fields="username,name,biography,website,followers_count,follows_count,media_count")
own=get(U+"/media",fields=F+",thumbnail_url",limit=60); out["own"]=own.get("data",own)
def val(i): return (i.get("values") or [{}])[0].get("value",(i.get("total_value") or {}).get("value"))
def ins(mid,names):
    x=get(mid+"/insights",metric=",".join(names))
    if "data" in x: return {i["name"]:val(i) for i in x["data"]}
    r={"ERR":x.get("ERR")}
    if "permission" in str(x).lower(): return r
    for n in names:
        y=get(mid+"/insights",metric=n)
        if "data" in y:
            for i in y["data"]: r[i["name"]]=val(i)
    return r
if isinstance(out["own"],list):
    for m in out["own"]:
        r=m.get("media_product_type")=="REELS"
        m["ins"]=ins(m["id"],["reach","views","saved","shares","total_interactions"]+(["ig_reels_avg_watch_time"] if r else ["follows","profile_visits"]))
        if "permission" in str(m["ins"].get("ERR")).lower(): break
out["acct"]=get(U+"/insights",metric="reach,follower_count",period="day")
out["follow_type"]=get(U+"/insights",metric="reach,views",period="day",metric_type="total_value",breakdown="follow_type")
json.dump(out,open("o.json","w"))
from PIL import Image
def sheet(ms,fn,n):
    ims=[]
    for m in ms[:n]:
        u=m.get("thumbnail_url") or (m.get("media_url") if m.get("media_type")!="VIDEO" else None)
        try: im=Image.open(io.BytesIO(urllib.request.urlopen(u,timeout=30).read())).convert("RGB"); im.thumbnail((300,400))
        except Exception: im=Image.new("RGB",(300,375),(90,0,0))
        ims.append(im)
    if not ims: return
    W=Image.new("RGB",(6*305,-(-len(ims)//6)*405))
    for i,im in enumerate(ims): W.paste(im,(i%6*305,i//6*405))
    W.save(fn,quality=72)
for a in ((out["info"]["media"],"i.jpg",24),(out["own"] if isinstance(out["own"],list) else [],"w.jpg",18)):
    try: sheet(*a)
    except Exception as e: print("sheet:",type(e).__name__)
