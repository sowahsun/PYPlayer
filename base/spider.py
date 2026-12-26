import json, time, warnings
warnings.filterwarnings("ignore")
try:
    import requests
except Exception:
    requests=None
class _Resp:
    def __init__(self,text,status=200,headers=None,content=b""):
        self.text=text; self.status_code=status; self.headers=headers or {}; self.content=content
    def json(self): return json.loads(self.text)
class _Net:
    def __init__(self,sp): self.sp=sp
    def get(self,url,headers=None,timeout=15): return self.sp.fetch(url,headers,timeout)
    def post(self,url,data=None,headers=None,timeout=15,**kw): return self.sp.post(url,data,headers,timeout)
    def req(self,url,opts=None):
        # 新版蜂蜜 net.req：返回 dict(content/status/headers)
        opts=opts or {}
        hdrs=opts.get("headers") or {}
        to=opts.get("timeout",15000); to=to/1000 if to>1000 else to
        try:
            if str(opts.get("method","GET")).upper()=="POST":
                r=self.sp.post(url,opts.get("data"),hdrs,to)
            else:
                r=self.sp.fetch(url,hdrs,to)
            return {"content":r.content,"status":r.status_code,"code":r.status_code,"headers":dict(r.headers or {})}
        except Exception as e:
            return {"error":str(e),"content":b"","status":0,"code":-1,"headers":{}}
    def json(self,url,opts=None):
        # 新版蜂蜜 net.json：直接返回解析后的 JSON
        opts=opts or {}
        hdrs=dict(opts.get("headers") or {})
        to=opts.get("timeout",15000); to=to/1000 if to>1000 else to
        if str(opts.get("method","GET")).upper()=="POST":
            data=opts.get("data")
            if opts.get("postType")=="json":
                import json as _j; data=_j.dumps(data); hdrs.setdefault("Content-Type","application/json")
            r=self.sp.post(url,data,hdrs,to)
        else:
            r=self.sp.fetch(url,hdrs,to)
        return r.json()
class Spider:
    def __init__(self):
        self.net=_Net(self)
        self._session=requests.Session() if requests else None
    def init(self,extend=""): pass
    def getName(self): return "PY源"
    def getProxyUrl(self): return ""
    def proxyUrl(self,params=None):
        # 新版蜂蜜 proxyUrl：图片等直接回原地址
        if isinstance(params,dict): return params.get("url","")
        return ""
    def fetch(self,url,headers=None,timeout=15,**kw):
        last=None
        for i in range(3):
            try:
                r=self._session.get(url,headers=headers or {},timeout=timeout,verify=False,allow_redirects=kw.get("allow_redirects",True))
                return _Resp(r.text,r.status_code,dict(r.headers),r.content)
            except Exception as e:
                last=e; time.sleep(0.5)
        raise last
    def post(self,url,data=None,headers=None,timeout=15,**kw):
        last=None
        for i in range(3):
            try:
                r=self._session.post(url,data=data,headers=headers or {},timeout=timeout,verify=False)
                return _Resp(r.text,r.status_code,dict(r.headers),r.content)
            except Exception as e:
                last=e; time.sleep(0.5)
        raise last
