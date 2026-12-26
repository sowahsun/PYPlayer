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
class Spider:
    def __init__(self):
        self.net=_Net(self)
        self._session=requests.Session() if requests else None
    def init(self,extend=""): pass
    def getName(self): return "PY源"
    def getProxyUrl(self): return ""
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
