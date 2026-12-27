# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import importlib.util, threading, html, queue, subprocess, shutil, os, sys, json, socket, inspect, hashlib, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse, unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _m in ("uuid","base64","random","gzip","zlib","lzma","hmac","ssl","struct","tempfile",
           "pprint","colorsys","collections","xml.etree.ElementTree","sqlite3","pathlib",
           "glob","bisect","binascii","traceback","string","secrets","difflib","ast",
           "zipfile","copy","datetime","urllib.request","urllib.error","http.cookiejar",
           "http.server","concurrent.futures","html.parser","pyquery"):
    try: __import__(_m)
    except Exception: pass

try:
    import ctypes as _ct
    _ct.windll.kernel32.SetErrorMode(0x0001|0x0002|0x8000)  # 抑制Windows加载失败弹窗
except Exception: pass
CACHE_KEY=b"v7v3Oju2im52AQD1"
def _aes_cbc(data,key,iv,encrypt=True):
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad,unpad
    c=AES.new(key,AES.MODE_CBC,iv)
    return c.encrypt(pad(data,16)) if encrypt else unpad(c.decrypt(data),16)
def load_spider(path,ext=""):
    tag=hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]
    raw=open(path,"rb").read()
    if raw.startswith(b"PYENC1"):
        code=_aes_cbc(raw[22:],CACHE_KEY,raw[6:22],False)
        mod=type(sys)("userspider_"+tag); mod.__file__=path
        exec(compile(code,path,"exec"),mod.__dict__)
    else:
        spec=importlib.util.spec_from_file_location("userspider_"+tag,path)
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    spider=mod.Spider()
    try:
        redir_url("http://127.0.0.1/","warmup")
        _CUR_SPIDER[0]=spider
        spider.getProxyUrl=lambda: f"http://127.0.0.1:{_REDIR_PORT[0]}/proxy?do=py"
    except Exception: pass
    if isinstance(ext,(dict,list)): ext=json.dumps(ext,ensure_ascii=False)
    try: spider.init(ext or "")
    except Exception: pass
    return spider

MEDIA_EXTS=(".mp4",".mkv",".avi",".mov",".webm",".ts",".m2ts",".mts",".flv",".wmv",
            ".mpg",".mpeg",".rmvb",".rm",".3gp",".m4v",".mp3",".flac",".wav",".m4a",".aac",".ogg")

def normalize_url(u):
    # 有些源返回解析选项列表 ['解析1','&data=...','解析2','&data=...']，取第一个解析地址拼好
    if isinstance(u,(list,tuple)):
        parts=[str(x) for x in u]
        for x in parts:
            if x.startswith("http"): return normalize_url(x)
        for x in parts:
            if x.startswith("&data="):
                import base64
                try:
                    info=json.loads(base64.b64decode(x[6:]+"==").decode("utf-8","ignore"))
                    base=info.get("p") or ""
                    if base: return normalize_url(base+info.get("url",""))
                except Exception: pass
        return parts[1] if len(parts)>1 else (parts[0] if parts else "")
    if isinstance(u,str) and "\\" in u: u=u.replace("\\","/")
    if isinstance(u,str) and "/share/" in u and ".m3u8" not in u:
        # 分享页：抓页面提取里面的m3u8
        try:
            import requests,re,warnings; warnings.filterwarnings("ignore")
            from urllib.parse import urljoin
            html=requests.get(u,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"},timeout=15,verify=False).text
            m=re.search(r'["\']([^"\']+\.m3u8[^"\']*)["\']',html)
            if m: return urljoin(u,m.group(1).replace("\\","/"))
        except Exception: pass
    if isinstance(u,str) and "?key=" in u and "&url=" in u:
        # 解析接口地址：请求它拿真实直链，别把接口地址塞给VLC
        try:
            import requests,warnings; warnings.filterwarnings("ignore")
            res=requests.get(u,timeout=15,verify=False).json()
            real=res.get("url") or (res.get("data") or {}).get("url")
            if real: return real
        except Exception: pass
    return u
def app_dir():
    return os.path.dirname(os.path.abspath(sys.argv[0]))

_UA_OK={}
def fetch_remote(url):
    import requests, warnings
    warnings.filterwarnings("ignore")
    is_py=urlparse(url).path.lower().endswith(".py")
    if is_py:
        uas=["python-requests/2.32.4","okhttp/5.5.1","okhttp/5.3.2",
             "Dalvik/2.1.0 (Linux; U; Android 13)",
             "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"]
    else:
        uas=["okhttp/5.5.1","okhttp/5.3.2","okhttp/4.10.0","python-requests/2.32.4",
             "Dalvik/2.1.0 (Linux; U; Android 13)",
             "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"]
    host=urlparse(url).netloc
    if host in _UA_OK:
        uas=[_UA_OK[host]]+[u for u in uas if u!=_UA_OK[host]]
    last=None
    for ua in uas:
        r=requests.get(url,headers={"User-Agent":ua},timeout=20,verify=False)
        last=r
        if r.status_code!=403:
            _UA_OK[host]=ua; break
    last.raise_for_status()
    return last

def decode_text(data):
    for enc in ("utf-8-sig","gb18030"):
        try: return data.decode(enc)
        except Exception: pass
    return data.decode("utf-8","replace")

def parse_config_text(text):
    out=[]; i=0; in_str=False; esc=False
    while i<len(text):
        c=text[i]
        if in_str:
            out.append(c)
            if esc: esc=False
            elif c=="\\": esc=True
            elif c=='"': in_str=False
            i+=1; continue
        if c=='"': in_str=True; out.append(c); i+=1; continue
        if text.startswith("//",i):
            j=text.find("\n",i); i=len(text) if j<0 else j; continue
        if text.startswith("/*",i):
            j=text.find("*/",i+2); i=len(text) if j<0 else j+2; continue
        out.append(c); i+=1
    cleaned=re.sub(r",\s*([}\]])",r"\1","".join(out))
    return json.loads(cleaned)

def fongmi_decode(text):
    t=text.strip()
    try:
        if t.startswith("2423"):
            decode=bytes.fromhex(t).decode("utf-8","replace").lower()
            key=decode[decode.index("$#")+2:decode.index("#$")].ljust(16,"0")[:16].encode()
            iv=decode[-13:].ljust(16,"0")[:16].encode()
            body=t[t.index("2324")+4:-26]
            return _aes_cbc(bytes.fromhex(body),key,iv,False).decode("utf-8","replace")
        if "**" in t:
            import base64
            return base64.b64decode(t.split("**")[-1].strip()).decode("utf-8","replace")
    except Exception:
        return text
    return text

def cache_remote_py(url,data=None):
    if data is None: data=fetch_remote(url).content
    if b"class Spider" not in data:
        raise ValueError("远程地址返回的不是PY站源脚本")
    name=unquote(os.path.basename(urlparse(url).path)) or "remote.py"
    name=re.sub(r'[<>:"/\\|?*]',"_",name)
    if not name.lower().endswith(".py"): name+=".py"
    folder=os.path.join(app_dir(),"remote_py"); os.makedirs(folder,exist_ok=True)
    base=os.path.join(folder,hashlib.md5(url.encode("utf-8")).hexdigest()[:12]+"_"+name)
    path=base+".bin"
    iv=os.urandom(16)
    tmp=path+".tmp"
    with open(tmp,"wb") as f: f.write(b"PYENC1"+iv+_aes_cbc(data,CACHE_KEY,iv,True))
    os.replace(tmp,path)
    try: os.remove(base)
    except Exception: pass
    return path

def resolve_ext(ext,base_url):
    if isinstance(ext,str) and ext.startswith(("./","../","/")):
        return urljoin(base_url,ext)
    return ext or ""

_REDIR={}; _REDIR_PORT=[0]; _CUR_SPIDER=[None]
def redir_url(real,title):
    import http.server,threading as _th
    from urllib.parse import quote,urlparse
    if not _REDIR_PORT[0]:
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/proxy"):
                    from urllib.parse import urlparse as _up,parse_qs
                    q={k:v[0] for k,v in parse_qs(_up(self.path).query).items()}
                    sp=_CUR_SPIDER[0]
                    try:
                        r=sp.localProxy(q) if sp else None
                        code,ct,body=r[0],r[1],r[2]
                        if isinstance(body,str): body=body.encode()
                        self.send_response(code); self.send_header("Content-Type",ct)
                        self.send_header("Content-Length",str(len(body))); self.end_headers()
                        self.wfile.write(body)
                    except Exception:
                        self.send_response(502); self.end_headers()
                    return
                token=urlparse(self.path).path.strip("/").split("/")[0]
                real=_REDIR.get(token)
                if not real: self.send_response(404); self.end_headers(); return
                if isinstance(real,tuple):
                    # 选择性代理：带UA/Referer拉流转发，m3u8内分片也改走代理
                    url,hdrs=real
                    try:
                        import requests,warnings; warnings.filterwarnings("ignore")
                        r=requests.get(url,headers=hdrs,timeout=20,verify=False,stream=True)
                        body=r.content
                        if b"#EXTM3U" in body[:200]:
                            from urllib.parse import urljoin
                            lines=[]
                            for ln in body.decode("utf-8","ignore").splitlines():
                                t=ln.strip()
                                if t and not t.startswith("#"):
                                    lines.append(proxy_url(urljoin(url,t),hdrs,"seg.ts"))
                                elif 'URI="' in ln:
                                    import re as _re
                                    ln=_re.sub(r'URI="([^"]+)"',lambda m:'URI="'+proxy_url(urljoin(url,m.group(1)),hdrs,"key.bin")+'"',ln)
                                    lines.append(ln)
                                else: lines.append(ln)
                            body="\n".join(lines).encode()
                        self.send_response(200)
                        self.send_header("Content-Type",r.headers.get("Content-Type","application/octet-stream"))
                        self.send_header("Content-Length",str(len(body))); self.end_headers()
                        self.wfile.write(body)
                    except Exception:
                        self.send_response(502); self.end_headers()
                    return
                self.send_response(302); self.send_header("Location",real); self.end_headers()
            def log_message(self,*a): pass
        srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H)
        _REDIR_PORT[0]=srv.server_address[1]
        _th.Thread(target=srv.serve_forever,daemon=True).start()
    token=hashlib.md5(str(real).encode()).hexdigest()[:12]
    _REDIR[token]=real
    return f"http://127.0.0.1:{_REDIR_PORT[0]}/{token}/{quote(title,safe='')}"
def proxy_url(real,hdrs,title):
    from urllib.parse import quote
    redir_url(real,title)  # 确保服务已启动
    token=hashlib.md5((str(real)+json.dumps(hdrs or {},sort_keys=True)).encode()).hexdigest()[:12]
    _REDIR[token]=(real,hdrs or {})
    return f"http://127.0.0.1:{_REDIR_PORT[0]}/{token}/{quote(title,safe='')}"
def maybe_proxy(u,hdrs,title="play.m3u8"):
    # 先直连探测：拿到正常m3u8就直连，被拦(HTML)才走本地代理
    if not isinstance(u,str) or ".m3u8" not in u: return u
    if "getM3u8" in u:
        h=dict(hdrs or {})
        h.setdefault("User-Agent","Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.0.3 Mobile/15E148 Safari/604.1")
        h.setdefault("Referer","http://jx.91by.top/")
        return proxy_url(u,h,title)  # 这类防盗链m3u8直接走代理
    try:
        import requests,warnings; warnings.filterwarnings("ignore")
        r=requests.get(u,headers={"User-Agent":"VLC/3.0.21 LibVLC/3.0.21"},timeout=10,verify=False)  # 用VLC的请求头探测，VLC能过才直连
        if b"#EXTM3U" in r.content[:200]: return u
    except Exception:
        return u
    return proxy_url(u,hdrs,title)

class VlcHttp:
    def __init__(self,port,password):
        import requests
        self.requests=requests; self.base=f"http://127.0.0.1:{port}/requests"
        self.auth=("",password)
        r=requests.get(self.base+"/status.xml",auth=self.auth,timeout=3)
        r.raise_for_status()
    def _get(self,path):
        r=self.requests.get(self.base+path,auth=self.auth,timeout=3)
        r.raise_for_status(); return r.text
    def playlist_ids(self):
        text=self._get("/playlist.xml")
        return [int(x) for x in re.findall(r'<leaf[^>]*\bid="(\d+)"',text)]
    def current_id(self):
        text=self._get("/playlist.xml")
        m=re.search(r'<leaf[^>]*\bid="(\d+)"[^>]*\bcurrent="current"',text)
        if not m: m=re.search(r'<leaf[^>]*\bcurrent="current"[^>]*\bid="(\d+)"',text)
        return int(m.group(1)) if m else -1
    def play_id(self,i):
        self._get(f"/status.xml?command=pl_play&id={i}")
    def enqueue(self,url,title="",header=None):
        from urllib.parse import quote
        q="/status.xml?command=in_enqueue&input="+quote(str(url),safe="")
        if title: q+="&option="+quote(":meta-title="+title,safe="")
        h=header or {}
        if h.get("User-Agent"): q+="&option="+quote(":http-user-agent="+h["User-Agent"],safe="")
        if h.get("Referer"): q+="&option="+quote(":http-referrer="+h["Referer"],safe="")
        self._get(q)
    def status(self):
        text=self._get("/status.xml")
        state=re.search(r"<state>([^<]*)</state>",text)
        t=re.search(r"<time>(-?\d+)</time>",text)
        return (state.group(1) if state else "",int(t.group(1)) if t else -1)

def call_search(spider,kw):
    fn=spider.searchContent
    try: n=len(inspect.signature(fn).parameters)
    except Exception: n=3
    if n>=3: return fn(kw,False,1)
    if n==2: return fn(kw,False)
    return fn(kw)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PY影视")
        self.geometry("1180x760")
        self.minsize(920,600)

        theme="dark"
        try: theme=json.load(open(os.path.join(app_dir(),"config.json"),encoding="utf-8")).get("theme","dark")
        except Exception: pass
        if theme=="light":
            self.BG="#f4f4f8"; self.SURFACE="#ffffff"; self.CARD="#ffffff"
            self.CARD_HOVER="#eceaf6"; self.BORDER="#d8d8e6"
            self.FG="#1c1c28"; self.FG_MUTED="#6a6a80"
            self.ACCENT="#7c5cff"; self.ACCENT_HOVER="#6a4aeb"
            self.INPUT_BG="#ffffff"
        else:
            self.BG="#12121c"; self.SURFACE="#1b1b2a"; self.CARD="#242438"
            self.CARD_HOVER="#30304c"; self.BORDER="#32324d"
            self.FG="#ececf5"; self.FG_MUTED="#9c9cb8"
            self.ACCENT="#7c5cff"; self.ACCENT_HOVER="#6a4aeb"
            self.INPUT_BG="#151522"
        self.configure(bg=self.BG)
        self._init_style()

        self.spider=None; self.vods=[]; self.eps=[]
        self._ui_queue=queue.Queue(); self.after(100,self._poll_ui)

        # 顶部栏
        self.top=top=tk.Frame(self,bg=self.SURFACE,highlightbackground=self.BORDER,highlightthickness=1)
        top.pack(fill="x")
        add_btn=ttk.Menubutton(top,text="＋ 添加")
        add_btn.pack(side="left",padx=(10,4),pady=8)
        add_menu=tk.Menu(add_btn,tearoff=0)
        add_menu.add_command(label="📁 打开本地PY/视频文件",command=self.open_py)
        add_menu.add_command(label="📂 选择本地源目录",command=self.pick_source_dir)
        add_menu.add_command(label="🌐 添加远程接口/PY链接",command=self.toggle_remote_row)
        add_btn["menu"]=add_menu
        self.source_box=ttk.Combobox(top,state="readonly",width=20)
        self.source_box.pack(side="left",padx=4,pady=8)
        self.source_box.bind("<<ComboboxSelected>>",lambda e:self.on_source_selected())
        tk.Label(top,text="历史",bg=self.SURFACE,fg=self.FG_MUTED).pack(side="left",padx=(4,0))
        self.history_box=ttk.Combobox(top,state="readonly",width=24)
        self.history_box.pack(side="left",padx=4,pady=8)
        self.history_box.bind("<<ComboboxSelected>>",lambda e:self.on_history_selected())
        more_btn=ttk.Menubutton(top,text="⋯")
        more_btn.pack(side="left",padx=4)
        more_menu=tk.Menu(more_btn,tearoff=0)
        more_menu.add_command(label="删除选中的历史",command=self.delete_history)
        more_menu.add_command(label="清除远程记录",command=self.clear_remote_record)
        more_menu.add_command(label="查看接口原始资料",command=self.view_remote_config)
        more_menu.add_command(label="🌙 深色主题",command=lambda:self.set_theme("dark"))
        more_menu.add_command(label="☀️ 浅色主题",command=lambda:self.set_theme("light"))
        more_btn["menu"]=more_menu

        self.history_items=[]; self._pending_remote=None
        self.source_files=[]; self.source_items=[]
        try:
            import windnd
            windnd.hook_dropfiles(self,func=self.on_drop)
        except Exception: pass

        self.kw=ttk.Combobox(top,width=26)
        self.kw.pack(side="left",padx=(8,4),pady=8)
        self.kw.bind("<Return>",lambda e:self.search())
        ttk.Button(top,text="✕",width=3,command=self.delete_search_hist).pack(side="left",padx=2)
        ttk.Button(top,text="搜索",style="Accent.TButton",command=self.search).pack(side="left",padx=4)
        ttk.Button(top,text="换线",command=lambda:self.play(skip_current=True)).pack(side="left",padx=4)
        hist_btn=ttk.Menubutton(top,text="观看历史")
        hist_btn.pack(side="left",padx=4)
        self.watch_menu=tk.Menu(hist_btn,tearoff=0)
        hist_btn["menu"]=self.watch_menu
        hist_btn.bind("<Button-1>",lambda e:self._fill_watch_menu())
        self.current_source=tk.Label(top,text="未打开",bg=self.SURFACE,fg="#7bd88f",font=("Microsoft YaHei UI",10,"bold"))
        self.current_source.pack(side="left",padx=8)

        # 远程行（默认隐藏）
        self.remote_frame=tk.Frame(self,bg=self.SURFACE,highlightbackground=self.BORDER,highlightthickness=1)
        tk.Label(self.remote_frame,text="别名",bg=self.SURFACE,fg=self.FG_MUTED).pack(side="left",padx=(10,4))
        self.remote_alias=ttk.Entry(self.remote_frame,width=12); self.remote_alias.pack(side="left",padx=4,pady=6)
        tk.Label(self.remote_frame,text="远程接口/PY链接",bg=self.SURFACE,fg=self.FG_MUTED).pack(side="left",padx=(6,4))
        self.remote_url=ttk.Entry(self.remote_frame); self.remote_url.pack(side="left",fill="x",expand=True,padx=4,pady=6)
        self.remote_url.bind("<Return>",lambda e:self.load_remote())
        ttk.Button(self.remote_frame,text="加载远程",style="Accent.TButton",command=self.load_remote).pack(side="left",padx=(4,10),pady=6)

        # 分类 + 分页
        nav=tk.Frame(self,bg=self.BG)
        nav.pack(fill="x",padx=12,pady=(8,2))
        tk.Label(nav,text="分类",bg=self.BG,fg=self.FG_MUTED).pack(side="left")
        self.cats=ttk.Combobox(nav,state="readonly",width=24)
        self.cats.bind("<<ComboboxSelected>>",lambda e:self.load_cat())
        self.cat_expanded=False
        pager=tk.Frame(nav,bg=self.BG); self.pager=pager; pager.pack(side="left")
        ttk.Button(pager,text="⬅ 上一页",command=lambda:self.turn_page(-1)).pack(side="left")
        self.page_label=tk.Label(pager,text="第1/1页",bg=self.BG,fg=self.FG,width=16)
        self.page_label.pack(side="left",padx=8)
        ttk.Button(pager,text="下一页 ➡",command=lambda:self.turn_page(1)).pack(side="left")
        tk.Label(pager,text="每页30个",bg=self.BG,fg=self.FG_MUTED).pack(side="left",padx=10)
        ttk.Button(pager,text="↻ 刷新",command=lambda:self.render_wall()).pack(side="left",padx=6)

        self.chips_frame=tk.Frame(self,bg=self.BG)
        self.chips_frame.pack(fill="x",padx=12,pady=(2,2))
        # 底部状态栏
        status_bar=tk.Frame(self,bg=self.SURFACE,highlightbackground=self.BORDER,highlightthickness=1)
        status_bar.pack(fill="x",side="bottom")
        self.status=tk.Label(status_bar,text="先打开一个PY源",bg=self.SURFACE,fg=self.FG_MUTED,anchor="w",padx=12,pady=5)
        self.status.pack(fill="x")

        self._page=0; self._page_size=30; self._shown=30
        self.mid=mid=tk.Frame(self,bg=self.BG)
        mid.pack(fill="both",expand=True,padx=12,pady=6)

        # 海报墙
        self.wall_frame=tk.Frame(mid,bg=self.BG)
        self.wall_frame.pack(side="left",fill="both",expand=True)
        self.wall_canvas=tk.Canvas(self.wall_frame,bg=self.BG,highlightthickness=0)
        wall_sb=ttk.Scrollbar(self.wall_frame,orient="vertical",command=self.wall_canvas.yview)
        self.wall_canvas.configure(yscrollcommand=wall_sb.set)
        wall_sb.pack(side="right",fill="y"); self.wall_canvas.pack(side="left",fill="both",expand=True)
        self.wall_inner=tk.Frame(self.wall_canvas,bg=self.BG)
        self._wall_win=self.wall_canvas.create_window((0,0),window=self.wall_inner,anchor="nw")
        self.wall_inner.bind("<Configure>",lambda e:self.wall_canvas.configure(scrollregion=self.wall_canvas.bbox("all")))
        self.wall_canvas.bind("<Configure>",self._wall_resized)
        self.wall_canvas.bind_all("<MouseWheel>",self._wall_wheel)
        self._wall_gen=0; self._wall_cols=0; self._img_cache={}; self._card_imgs=[]

        # 选集/详情页
        self.detail_frame=tk.Frame(mid,bg=self.BG)
        dtop=tk.Frame(self.detail_frame,bg=self.BG)
        dtop.pack(fill="x",pady=(2,8))
        ttk.Button(dtop,text="⬅ 返回海报",command=self.show_wall).pack(side="left")
        self.detail_title=tk.Label(dtop,text="",bg=self.BG,fg=self.FG,font=("Microsoft YaHei UI",14,"bold"))
        self.detail_title.pack(side="left",padx=12)
        line_frame=tk.Frame(self.detail_frame,bg=self.SURFACE,highlightbackground=self.BORDER,highlightthickness=1)
        line_frame.pack(fill="x",pady=(0,8))
        tk.Label(line_frame,text="播放线路",bg=self.SURFACE,fg=self.FG_MUTED).pack(side="left",padx=(10,6),pady=6)
        self.lines=ttk.Combobox(line_frame,state="readonly")
        self.lines.pack(side="left",fill="x",expand=True,padx=(0,10),pady=6)
        self.lines.bind("<<ComboboxSelected>>",lambda e:self.show_eps())
        body=tk.Frame(self.detail_frame,bg=self.BG); body.pack(fill="both",expand=True)
        left=tk.Frame(body,bg=self.BG); left.pack(side="left",fill="y",padx=(0,14),pady=2)
        self.poster=tk.Label(left,text="暂无海报",bg=self.CARD,fg=self.FG_MUTED,
                             width=18,height=11,font=("Microsoft YaHei UI",9),
                             highlightbackground=self.BORDER,highlightthickness=1)
        self.poster.pack(anchor="n")
        right=tk.Frame(body,bg=self.BG); right.pack(side="left",fill="both",expand=True,pady=2)
        tk.Label(right,text="选集列表",bg=self.BG,fg=self.FG_MUTED,anchor="w").pack(fill="x",pady=(0,4))
        ep_box=tk.Frame(right,bg=self.SURFACE,highlightbackground=self.BORDER,highlightthickness=1)
        ep_box.pack(fill="both",expand=True)
        ep_sb=ttk.Scrollbar(ep_box,orient="vertical")
        self.eplist=tk.Listbox(ep_box,bg=self.SURFACE,fg=self.FG,selectbackground=self.ACCENT,
                               selectforeground="#ffffff",borderwidth=0,highlightthickness=0,
                               activestyle="none",font=("Microsoft YaHei UI",10),yscrollcommand=ep_sb.set)
        ep_sb.config(command=self.eplist.yview)
        ep_sb.pack(side="right",fill="y")
        self.eplist.pack(side="left",fill="both",expand=True,padx=6,pady=6)
        self.eplist.bind("<<ListboxSelect>>",lambda e:self.play())
        self.info=tk.Text(right,height=4,bg=self.SURFACE,fg=self.FG_MUTED,borderwidth=0,
                          highlightthickness=1,highlightbackground=self.BORDER,
                          font=("Microsoft YaHei UI",9),wrap="word",padx=8,pady=6)
        self.info.pack(fill="x",pady=(8,0))

        # 播放对象保留给 mpv 兜底
        self.player_frame=tk.Frame(self,bg="black",height=320)
        self.progress=ttk.Scale(self,from_=0,to=100,orient="horizontal",command=self.on_seek_bar)
        self.time_label=ttk.Label(self,text="00:00 / 00:00")
        ctl=tk.Frame(self); self.ctl=ctl
        self.after(1000,self.poll_progress)
        for label,cmd in [("⏯暂停/继续",self.pause),("⏹停止",self.stop),("⏮上一集",lambda:self.step_ep(-1)),("⏭下一集",lambda:self.step_ep(1)),("⏪-10秒",lambda:self.seek(-10)),("⏩+10秒",lambda:self.seek(10)),("🔊音量+",lambda:self.vol(10)),("🔉音量-",lambda:self.vol(-10))]:
            ttk.Button(ctl,text=label,command=cmd).pack(side="left",padx=3)
        self.mpv_proc=None; self.vlc_proc=None; self.play_token=0
        self.ep_names=[]; self.detail_vod=None

        self.load_config()

    def _init_style(self):
        style=ttk.Style(self)
        try: style.theme_use("clam")
        except Exception: pass
        style.configure(".",background=self.BG,foreground=self.FG,font=("Microsoft YaHei UI",9))
        style.configure("TFrame",background=self.BG)
        style.configure("TLabel",background=self.BG,foreground=self.FG)
        style.configure("TButton",background=self.SURFACE,foreground=self.FG,
                        borderwidth=1,relief="flat",padding=(9,4),
                        bordercolor=self.BORDER,lightcolor=self.SURFACE,darkcolor=self.SURFACE)
        style.map("TButton",
                  background=[("active",self.CARD_HOVER),("pressed",self.ACCENT)],
                  foreground=[("active","#ffffff"),("pressed","#ffffff")],
                  bordercolor=[("active",self.ACCENT)])
        style.configure("Accent.TButton",background=self.ACCENT,foreground="#ffffff",
                        borderwidth=0,relief="flat",padding=(10,4),
                        bordercolor=self.ACCENT,lightcolor=self.ACCENT,darkcolor=self.ACCENT)
        style.map("Accent.TButton",
                  background=[("active",self.ACCENT_HOVER),("pressed","#5840c9")],
                  foreground=[("active","#ffffff")])
        style.configure("TMenubutton",background=self.SURFACE,foreground=self.FG,
                        borderwidth=1,relief="flat",padding=(9,4),
                        bordercolor=self.BORDER,lightcolor=self.SURFACE,darkcolor=self.SURFACE)
        style.map("TMenubutton",background=[("active",self.CARD_HOVER)])
        style.configure("TEntry",fieldbackground=self.INPUT_BG,background=self.INPUT_BG,
                        foreground=self.FG,insertcolor=self.FG,
                        bordercolor=self.BORDER,lightcolor=self.BORDER,darkcolor=self.BORDER,
                        padding=5)
        style.map("TEntry",bordercolor=[("focus",self.ACCENT)])
        style.configure("TCombobox",fieldbackground=self.INPUT_BG,background=self.SURFACE,
                        foreground=self.FG,arrowcolor=self.FG_MUTED,
                        bordercolor=self.BORDER,lightcolor=self.BORDER,darkcolor=self.BORDER,
                        padding=4)
        style.map("TCombobox",
                  fieldbackground=[("readonly",self.INPUT_BG)],
                  foreground=[("readonly",self.FG)],
                  bordercolor=[("focus",self.ACCENT)])
        style.configure("Vertical.TScrollbar",background=self.SURFACE,troughcolor=self.BG,
                        bordercolor=self.BG,arrowcolor=self.FG_MUTED)
        style.map("Vertical.TScrollbar",background=[("active",self.BORDER)])

    def on_seek_bar(self,val):
        if getattr(self,"_duration",0):
            self._ipc(["seek",float(val)/100*self._duration,"absolute"])
    def _ipc_get(self,prop):
        try:
            with open(r"\\.\pipe\pyplayer-mpv","r+b",buffering=0) as f:
                f.write((json.dumps({"command":["get_property",prop]})+"\n").encode())
                return json.loads(f.readline()).get("data")
        except Exception: return None
    def poll_progress(self):
        pos=self._ipc_get("time-pos"); dur=self._ipc_get("duration")
        if pos is not None and dur:
            self._duration=dur; self.progress.set(pos/dur*100)
            fmt=lambda t:f"{int(t//60):02d}:{int(t%60):02d}"
            self.time_label.config(text=f"{fmt(pos)} / {fmt(dur)}")
        self.after(1000,self.poll_progress)
    def _ipc(self,cmd):
        try:
            with open(r"\\.\pipe\pyplayer-mpv","r+b",buffering=0) as f:
                f.write((json.dumps({"command":cmd})+"\n").encode())
        except Exception: pass
    def pause(self): self._ipc(["cycle","pause"])
    def stop(self):
        self.play_token+=1
        if self.mpv_proc: self.mpv_proc.kill(); self.mpv_proc=None
        if self.vlc_proc: self.vlc_proc.kill(); self.vlc_proc=None
    def seek(self,n): self._ipc(["seek",n,"relative"])
    def vol(self,n): self._ipc(["add","volume",n])
    def step_ep(self,n):
        i=self.eplist.curselection()
        if not i: return
        j=i[0]+n
        if 0<=j<len(self.eps):
            self.eplist.selection_clear(0,"end"); self.eplist.selection_set(j); self.play()
    def fullscreen(self):
        self._fs=not getattr(self,"_fs",False)
        self.attributes("-fullscreen",self._fs)
        if self._fs: self.bind("<Escape>",lambda e:self.fullscreen())
    def show_wall(self):
        self.detail_frame.pack_forget()
        self.wall_frame.pack(side="left",fill="both",expand=True)
    def show_detail_page(self):
        self.wall_frame.pack_forget()
        self.detail_frame.pack(fill="both",expand=True)
    def batch(self):
        folder=filedialog.askdirectory()
        if not folder: return
        self.status.config(text="批量检测中，看测试日志.txt")
        def work():
            import batch_test, sys
            sys.argv=["batch_test.py",folder]
            batch_test.main()
            return "完成"
        self.run_async(work,lambda r:self.status.config(text="批量检测完成，看报告.csv"))
    def _ui(self,fn):
        self._ui_queue.put(fn)
    def _poll_ui(self):
        try:
            while True: self._ui_queue.get_nowait()()
        except queue.Empty: pass
        except Exception: pass
        self.after(100,self._poll_ui)
    def run_async(self,fn,done):
        def work():
            try: r=fn()
            except Exception as e: r=e
            self._ui(lambda:done(r))
        threading.Thread(target=work,daemon=True).start()
    def on_drop(self,files):
        paths=[]
        for f in files:
            try:
                paths.append(f.decode("utf-8") if isinstance(f,bytes) else str(f))
            except Exception:
                paths.append(f.decode("gb18030","replace") if isinstance(f,bytes) else str(f))
        for path in paths:
            if path.lower().endswith(".py"):
                self.after(100,lambda p=path:self.load_source(p,record=True)); return
            if path.lower().endswith(MEDIA_EXTS):
                media=[p for p in paths if p.lower().endswith(MEDIA_EXTS)]
                self.after(100,lambda m=media:self.play_local_files(m)); return
        self.status.config(text="拖进来的文件不支持，只认PY脚本和常见音视频")
    def play_local_files(self,paths):
        paths=[p for p in paths if os.path.exists(p)]
        if not paths:
            self.status.config(text="本地文件不存在"); return
        self.status.config(text=f"本地播放：{os.path.basename(paths[0])}"
            +(f" 等{len(paths)}个文件" if len(paths)>1 else ""))
        self.on_play((paths if len(paths)>1 else paths[0],{}))
    def config_path(self):
        return os.path.join(app_dir(),"config.json")
    def read_cfg(self):
        try: return json.load(open(self.config_path(),encoding="utf-8"))
        except Exception: return {}
    def save_cfg(self,**kw):
        cfg=self.read_cfg(); cfg.update(kw)
        try: json.dump(cfg,open(self.config_path(),"w",encoding="utf-8"),ensure_ascii=False)
        except Exception: pass
    def _history_label(self,h):
        if h.get("kind") in ("dir","file"): return "📁 "+str(h.get("value") or "")
        return "🌐 "+str(h.get("alias") or h.get("value") or "")
    def _refresh_history_box(self):
        self.history_box["values"]=[self._history_label(h) for h in self.history_items]
        if self.history_items: self.history_box.current(0)
        else: self.history_box.set("")
    def _add_history(self,kind,value,alias=""):
        old=[h for h in self.history_items if not (h.get("kind")==kind and h.get("value")==value)]
        if not alias:
            for h in self.history_items:
                if h.get("kind")==kind and h.get("value")==value: alias=h.get("alias") or ""
        self.history_items=[{"kind":kind,"value":value,"alias":alias}]+old
        self.history_items=self.history_items[:10]
        self.save_cfg(histories=self.history_items)
        self._refresh_history_box()
    def on_history_selected(self):
        i=self.history_box.current()
        if not (0<=i<len(self.history_items)): return
        h=self.history_items[i]
        self._add_history(h["kind"],h["value"],h.get("alias") or "")
        if h["kind"]=="dir":
            self.save_cfg(source_dir=h["value"])
            try: self.set_source_dir(h["value"])
            except Exception as e: self._err_status("目录打开失败",e)
        elif h["kind"]=="file":
            self.load_source(h["value"])
        else:
            self.load_remote(h["value"],h.get("alias") or "")
    def delete_history(self):
        i=self.history_box.current()
        if not (0<=i<len(self.history_items)):
            self.status.config(text="没有选中的历史记录"); return
        h=self.history_items.pop(i)
        self.save_cfg(histories=self.history_items)
        self._refresh_history_box()
        self.status.config(text="已删除历史："+self._history_label(h))
    def _fill_watch_menu(self):
        m=self.watch_menu; m.delete(0,"end")
        cfg=self.read_cfg(); watch=cfg.get("watch",{}) or {}
        titles=cfg.get("watch_list") or list(watch.keys())
        if not titles:
            m.add_command(label="暂无观看历史",state="disabled"); return
        for t in titles[:20]:
            ep=int(watch.get(t,0) or 0)+1
            m.add_command(label=f"{t} · 第{ep}集",command=lambda title=t:self._play_from_history(title))
            m.add_command(label=f"　✕ 删除「{t}」",command=lambda title=t:self._del_watch(title))
        m.add_separator()
        m.add_command(label="一键清除所有历史",command=self._clear_watch)
    def _del_watch(self,title):
        cfg=self.read_cfg(); watch=cfg.get("watch",{}) or {}; watch.pop(title,None)
        wl=[x for x in (cfg.get("watch_list") or []) if x!=title]
        self.save_cfg(watch=watch,watch_list=wl)
        self.status.config(text=f"已删除历史：{title}")
    def _clear_watch(self):
        self.save_cfg(watch={},watch_list=[])
        self.status.config(text="观看历史已全部清除")
    def _play_from_history(self,title):
        if not self.spider:
            self.status.config(text="先选一个站源，再点历史续播"); return
        self.status.config(text=f"正在用当前站源搜索「{title}」…")
        def work():
            try:
                r=self.spider.searchContent(title,False) or {}
                lst=r.get("list") or []
                hit=next((x for x in lst if x.get("vod_name")==title),lst[0] if lst else None)
                if not hit: raise Exception("当前站源没搜到")
                self._ui(lambda hit=hit:(setattr(self,"vods",[hit]),setattr(self,"_shown",30),self.render_wall(),self.detail(0)))
            except Exception as e:
                self._ui(lambda e=e:self.status.config(text=f"历史续播失败：{e}"))
        threading.Thread(target=work,daemon=True).start()
    def set_theme(self,theme):
        self.save_cfg(theme=theme)
        self.status.config(text="主题已切换，重启播放器生效")
    def toggle_remote_row(self):
        if self.remote_frame.winfo_ismapped():
            self.remote_frame.pack_forget()
        else:
            self.remote_frame.pack(fill="x",padx=12,pady=(2,0),after=self.top)
            self.remote_url.focus_set()
    def load_config(self):
        cfg=self.read_cfg()
        hist=cfg.get("histories")
        if isinstance(hist,list) and hist:
            self.history_items=[h for h in hist if isinstance(h,dict) and h.get("kind") in ("dir","remote","file") and h.get("value")][:10]
        else:
            self.history_items=[]
            if cfg.get("source_dir"): self.history_items.append({"kind":"dir","value":cfg["source_dir"],"alias":""})
            if cfg.get("remote_url"): self.history_items.append({"kind":"remote","value":cfg["remote_url"],"alias":""})
            if self.history_items: self.save_cfg(histories=self.history_items)
        self._refresh_history_box()
        self.kw["values"]=cfg.get("search_hist",[]) or []
        if self.history_items:
            h=self.history_items[0]
            if h["kind"]=="dir":
                try: self.set_source_dir(h["value"])
                except Exception: pass
            elif h["kind"]=="file":
                self.after(300,lambda:self.load_source(h["value"],record=True))
                for hh in self.history_items[1:]:
                    if hh["kind"]=="remote":
                        self.after(800,lambda hh=hh:self.load_remote(hh["value"],hh.get("alias") or "",populate_only=True))
                        break
            else:
                self.load_remote(h["value"],h.get("alias") or "")
    def _item_id(self,item):
        return item.get("path") or item.get("url") or item.get("name")
    def _remembered_index(self,context,items):
        last=(self.read_cfg().get("last_sources") or {}).get(context)
        for i,it in enumerate(items):
            if self._item_id(it)==last: return i
        return 0
    def _remember_source(self,item):
        context=getattr(self,"source_context",None)
        if not context: return
        cfg=self.read_cfg(); last=cfg.get("last_sources") or {}
        last[context]=self._item_id(item)
        self.save_cfg(last_sources=last)
    def pick_source_dir(self):
        folder=filedialog.askdirectory()
        if folder:
            self.save_cfg(source_dir=folder); self._add_history("dir",folder)
            self.set_source_dir(folder)
    def set_source_dir(self,folder):
        self.source_context="dir:"+os.path.abspath(folder)
        self.source_files=[os.path.join(folder,f) for f in sorted(os.listdir(folder)) if f.lower().endswith(".py")]
        self.source_items=[{"name":os.path.basename(f),"kind":"local","path":f,"ext":""} for f in self.source_files]
        self.source_box["values"]=[i["name"] for i in self.source_items]
        if self.source_items:
            i=self._remembered_index(self.source_context,self.source_items)
            self.source_box.current(i)
            self.load_source_item(self.source_items[i])
    def on_source_selected(self):
        i=self.source_box.current()
        if 0<=i<len(self.source_items): self.load_source_item(self.source_items[i])
    def set_current_source(self,text):
        self._src_label=text; self._cat_label=""; self._refresh_current()
    def _refresh_current(self,count=None):
        parts=[getattr(self,"_src_label","未打开")]
        if getattr(self,"_cat_label",""): parts.append(self._cat_label)
        if count is not None: parts.append(f"详情{count}条")
        text=" / ".join(parts)
        self.current_source.config(text=text)
        self.title("PY影视 - "+text)
    def _err_status(self,prefix,e):
        msg=str(e)
        if "SSL" in msg or "ssl" in msg: msg="连接失败（SSL握手被源站拒绝），换个分类或稍后再试"
        elif len(msg)>60: msg=msg[:60]+"…"
        self.status.config(text=prefix+"："+msg)
    def clear_wall(self):
        self.vods=[]; self._page=0; self.cat_ids=[]
        self.cats["values"]=[]; self.cats.set(""); self.cat_names=[]; self._render_chips()
        self.show_wall(); self.render_wall()
    def _cleanup_playback(self):
        # 切站源前清理关卡：令牌作废+关VLC并确认进程真死，清不干净不继续
        self.play_token+=1
        self.eps=[]; self.detail_vod=None; self.detail_spider=None
        try: self.eplist.delete(0,"end")
        except Exception: pass
        if self.vlc_proc:
            try: self.vlc_proc.kill(); self.vlc_proc.wait(timeout=3)
            except Exception: pass
            self.vlc_proc=None
        for _ in range(10):
            try:
                r=subprocess.run(["tasklist","/FI","IMAGENAME eq vlc.exe"],capture_output=True,text=True,timeout=5,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                if "vlc.exe" not in (r.stdout or ""): break
                subprocess.run(["taskkill","/IM","vlc.exe","/F"],capture_output=True,timeout=5,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            except Exception: break
            time.sleep(0.3)
    def load_source_item(self,item):
        # 令牌+状态立刻清（旧播放马上被拦），关进程查进程放后台，切换不等待
        self.play_token+=1
        self.eps=[]; self.detail_vod=None; self.detail_spider=None
        try: self.eplist.delete(0,"end")
        except Exception: pass
        threading.Thread(target=self._cleanup_playback,daemon=True).start()
        self._remember_source(item); self.clear_wall()
        if item in self.source_items: self.source_box.current(self.source_items.index(item))
        self.set_current_source(("远程：" if item["kind"]=="remote" else "本地：")+item["name"])
        if item["kind"]=="remote":
            self.load_remote_py(item["url"],item.get("ext",""),item["name"])
        else:
            self.load_source(item["path"],item.get("ext",""))
    def load_source(self,path,ext="",record=False):
        if str(path).lower().startswith(("http://","https://")):
            self.load_remote_py(path,ext); return
        self.clear_wall()
        if record:
            self._add_history("file",os.path.abspath(path))
            ap=os.path.abspath(path)
            self.source_items=[i for i in self.source_items if i.get("path")!=ap]
            self._pinned_local={"name":"📁 "+os.path.basename(path),"kind":"local","path":ap,"ext":""}
            self.source_items.insert(0,self._pinned_local)
            self.source_box["values"]=[i["name"] for i in self.source_items]
            self.source_box.current(0)
            if not any(i.get("kind")=="remote" for i in self.source_items):
                for hh in self.history_items:
                    if hh["kind"]=="remote":
                        self.after(500,lambda hh=hh:self.load_remote(hh["value"],hh.get("alias") or "",populate_only=True))
                        break
        self.set_current_source("本地："+os.path.basename(path))
        try:
            self.spider=load_spider(path,ext)
        except Exception as e:
            self._err_status("加载失败",e); return
        self.status.config(text="加载中…")
        spider=self.spider
        def work():
            try: live=spider.liveContent("")
            except Exception: live=""
            if live and "#EXTM3U" in str(live): return {"live":live}
            return spider.homeContent(False)
        self.run_async(work,self.on_home)
    def clear_remote_record(self):
        self.remote_url.delete(0,"end"); self.remote_alias.delete(0,"end")
        self.history_items=[h for h in self.history_items if h.get("kind")!="remote"]
        self._refresh_history_box()
        cfg=self.read_cfg(); cfg["remote_url"]=""
        last=cfg.get("last_sources") or {}
        cfg["last_sources"]={k:v for k,v in last.items() if not k.startswith("remote:")}
        cfg["histories"]=self.history_items
        try: json.dump(cfg,open(self.config_path(),"w",encoding="utf-8"),ensure_ascii=False)
        except Exception: pass
        try: os.remove(os.path.join(app_dir(),"接口原始资料.json"))
        except Exception: pass
        self.status.config(text="远程接口历史已清除")
    def view_remote_config(self):
        path=os.path.join(app_dir(),"接口原始资料.json")
        if os.path.exists(path):
            try: os.startfile(path)
            except Exception as e: self._err_status("打开失败",e)
        else:
            self.status.config(text="还没有加载过远程接口，先点加载远程")
    def load_remote(self,url=None,alias=None,populate_only=False):
        if url is None:
            url=self.remote_url.get().strip().strip('"').strip("'")
            alias=self.remote_alias.get().strip()
        if not url.lower().startswith(("http://","https://")):
            self.status.config(text="远程地址要以http://或https://开头"); return
        self._pending_remote=(url,alias or ""); self._populate_only=populate_only
        self.status.config(text="读取远程接口中...")
        def work():
            r=fetch_remote(url); data=r.content; final=r.url
            text=decode_text(data).lstrip("\ufeff \r\n\t")
            if urlparse(final).path.lower().endswith(".py") or "class Spider" in text:
                path=cache_remote_py(final,data)
                return ("py",final,load_spider(path))
            cfg=parse_config_text(fongmi_decode(text))
            try: open(os.path.join(app_dir(),"接口原始资料.json"),"w",encoding="utf-8").write(text)
            except Exception: pass
            sites=cfg.get("sites") if isinstance(cfg,dict) else None
            if not isinstance(sites,list): raise ValueError("远程地址不是PY脚本，也不是带sites的JSON接口")
            items=[]; skipped=0
            for s in sites:
                if not isinstance(s,dict): skipped+=1; continue
                api=str(s.get("api") or "")
                if s.get("type")!=3 or not urlparse(api).path.lower().endswith(".py"):
                    skipped+=1; continue
                name=str(s.get("name") or s.get("key") or os.path.basename(urlparse(api).path))
                items.append({"name":name,"kind":"remote","url":urljoin(final,api),
                              "ext":resolve_ext(s.get("ext",""),final)})
            return ("config",final,items,skipped)
        self.run_async(work,self.on_remote_loaded)
    def on_remote_loaded(self,r):
        if isinstance(r,Exception):
            self._err_status("远程加载失败",r); return
        if self._pending_remote:
            self._add_history("remote",self._pending_remote[0],self._pending_remote[1])
            self._pending_remote=None
            self.remote_url.delete(0,"end"); self.remote_alias.delete(0,"end")
            self.remote_frame.pack_forget()
            self.save_cfg(remote_url="")
        if r[0]=="py":
            self.spider=r[2]; self.status.config(text="加载中…")
            spider=self.spider
            def work():
                try: live=spider.liveContent("")
                except Exception: live=""
                if live and "#EXTM3U" in str(live): return {"live":live}
                return spider.homeContent(False)
            self.run_async(work,self.on_home); return
        _,final,items,skipped=r
        self.source_context="remote:"+final
        pinned=getattr(self,"_pinned_local",None)
        self.source_items=([pinned] if pinned else [])+items; self.source_files=[]
        self.source_box["values"]=[i["name"] for i in self.source_items]
        if getattr(self,"_populate_only",False) and pinned:
            self._populate_only=False; self.source_box.current(0); return
        if items:
            i=self._remembered_index(self.source_context,items)
            self.source_box.current(i+(1 if pinned else 0))
            self.status.config(text=f"远程接口读到{len(items)}个PY站源，自动加载{items[i]['name']}"
                +(f"（跳过{skipped}个非PY站源）" if skipped else ""))
            self.load_source_item(items[i])
        else:
            self.source_box.set("接口里没有PY站源")
            self.status.config(text="远程接口里没有PY站源")
    def load_remote_py(self,url,ext="",name=""):
        self.set_current_source("远程："+(name or unquote(os.path.basename(urlparse(url).path)) or url))
        self.status.config(text=f"下载远程PY中：{name or url}")
        def work():
            spider=load_spider(cache_remote_py(url),ext)
            try: live=spider.liveContent("")
            except Exception: live=""
            home={"live":live} if live and "#EXTM3U" in str(live) else spider.homeContent(False)
            return (spider,home)
        def done(r):
            if isinstance(r,Exception):
                self._err_status("远程PY加载失败",r); return
            self.spider=r[0]; self.on_home(r[1])
        self.run_async(work,done)
    def open_py(self):
        path=filedialog.askopenfilename(filetypes=[
            ("PY脚本和音视频","*.py "+" ".join("*"+e for e in MEDIA_EXTS)),
            ("Python","*.py"),("音视频"," ".join("*"+e for e in MEDIA_EXTS)),("所有文件","*.*")])
        if not path: return
        if path.lower().endswith(MEDIA_EXTS): self.play_local_files([path])
        else: self.load_source(path,record=True)

    def _wall_resized(self,e):
        self.wall_canvas.itemconfigure(self._wall_win,width=e.width)
        cols=max(1,e.width//182)
        if cols!=self._wall_cols:
            self._wall_cols=cols
            if getattr(self,"vods",None): self.render_wall()
    def _wall_wheel(self,e):
        try:
            if self.wall_canvas.yview()[1]>0.85 and self._shown<len(getattr(self,"vods",[])):
                old=self._shown; self._shown+=30; self._keep_scroll=True; self.render_wall(append_from=old)
        except Exception: pass
        if not self.wall_frame.winfo_ismapped(): return
        try: self.wall_canvas.yview_scroll(int(-e.delta/120),"units")
        except Exception: pass
    def turn_page(self,d):
        # 按页渲染:分类模式翻页才拉那一页,不后台全拉
        if getattr(self,"_cat_spider",None) is not None and getattr(self,"_cat_pagecount",1)>1:
            new=min(max(1,getattr(self,"_cat_pg",1)+d),self._cat_pagecount)
            if new!=getattr(self,"_cat_pg",1):
                self._cat_pg=new; spider=self._cat_spider; tid=self._cat_tid
                self.status.config(text="加载中…")
                self.run_async(lambda:spider.categoryContent(tid,new,False,{}),self.on_list)
            return
        pages=max(1,(len(getattr(self,"vods",[]))+self._page_size-1)//self._page_size)
        new=min(max(0,self._page+d),pages-1)
        if new!=self._page:
            self._page=new; self.show_wall(); self.render_wall()
    def render_wall(self,append_from=None):
        # append_from不为None时只追加新卡片，不重建已有海报，避免下拉假死
        if append_from is None:
            self._wall_gen+=1
            for w in self.wall_inner.winfo_children(): w.destroy()
            self._card_imgs=[]
        gen=self._wall_gen
        cols=self._wall_cols or 5
        total=len(self.vods)
        self.page_label.config(text=f"已显示{min(self._shown,total)}/{total}个 · 下拉继续加载")
        start=append_from or 0
        jobs=[]
        for j in range(start,min(self._shown,total)):
            v=self.vods[j]; i=j
            card=tk.Frame(self.wall_inner,width=172,height=276,bg=self.CARD,
                          highlightbackground=self.BORDER,highlightthickness=1,bd=0)
            card.grid(row=j//cols,column=j%cols,padx=5,pady=5,sticky="n")
            card.grid_propagate(False)
            name=str(v.get("vod_name") or "")
            src=str(v.get("_source") or "")
            img=tk.Label(card,text=name[:14],bg="#2b2b40",fg=self.FG_MUTED,
                         width=18,height=10,wraplength=148,justify="center",
                         font=("Microsoft YaHei UI",9),bd=0)
            img.pack(padx=8,pady=(8,4))
            play_icon=tk.Label(card,text="▶",bg="#7c5cff",fg="white",font=("",11,"bold"),bd=0,padx=5,pady=1)
            play_icon.place(x=128,y=196)
            title=tk.Label(card,text=name,bg=self.CARD,fg=self.FG,
                           wraplength=154,height=2,anchor="n",justify="center",
                           font=("Microsoft YaHei UI",9,"bold"),bd=0)
            title.pack(fill="x",padx=6)
            sub=str(v.get("vod_remarks") or v.get("vod_year") or "")
            meta=" · ".join(x for x in (src,sub) if x)
            meta_lbl=None
            if meta:
                meta_lbl=tk.Label(card,text=meta[:22],bg=self.CARD,fg=self.FG_MUTED,
                                  font=("Microsoft YaHei UI",8),bd=0)
                meta_lbl.pack(side="bottom",pady=(0,6))
            widgets=[card,img,title,play_icon]+([meta_lbl] if meta_lbl else [])
            for w in widgets:
                w.configure(cursor="hand2")
                w.bind("<Button-1>",lambda e,idx=i:self.detail(idx))
                w.bind("<Enter>",lambda e,ws=widgets:[x.config(bg=self.CARD_HOVER) for x in ws if x is not img])
                w.bind("<Leave>",lambda e,ws=widgets:[x.config(bg=self.CARD) for x in ws if x is not img])
            pic=v.get("vod_pic")
            if pic and not str(pic).startswith("data:"): jobs.append((img,str(pic)))
        if getattr(self,"_keep_scroll",False):
            self._keep_scroll=False
        else:
            self.wall_canvas.yview_moveto(0)
        if jobs: threading.Thread(target=self._load_wall_imgs,args=(jobs,gen),daemon=True).start()
    def _load_wall_imgs(self,jobs,gen):
        import requests,io
        def one(job):
            label,url=job
            if url in self._img_cache: return (label,self._img_cache[url])
            try:
                data=requests.get(url,timeout=8,headers={"User-Agent":"Mozilla/5.0"},verify=False).content
                from PIL import Image
                im=Image.open(io.BytesIO(data)).convert("RGB")
                im.thumbnail((154,204))
                self._img_cache[url]=im
                return (label,im)
            except Exception:
                return (label,None)
        with ThreadPoolExecutor(max_workers=8) as pool:
            for label,im in pool.map(one,jobs):
                if im is None: continue
                def apply(label=label,im=im):
                    if gen!=self._wall_gen: return
                    try:
                        from PIL import ImageTk
                        photo=ImageTk.PhotoImage(im)
                        self._card_imgs.append(photo)
                        label.config(image=photo,text="",width=154,height=204,anchor="center")
                    except Exception: pass
                self._ui(apply)
    def on_home(self,r):
        if isinstance(r,dict) and r.get("live"):
            self.vods=[]
            name=""
            for line in str(r["live"]).splitlines():
                if line.startswith("#EXTINF"):
                    name=line.split(",",1)[-1].strip()
                elif line.strip() and not line.startswith("#"):
                    self.vods.append({"vod_id":line.strip(),"vod_name":name or line.strip(),"live":True})
            self._page=0; self.show_wall(); self.render_wall()
            self.status.config(text=f"直播{len(self.vods)}个频道，单击播放")
            return
        if isinstance(r,Exception): self._err_status("加载失败",r); return
        classes=r.get("class") or []
        self.cat_ids=[c.get("type_id") for c in classes]
        self.cats["values"]=[c.get("type_name") for c in classes]
        self.cat_names=[c.get("type_name") for c in classes]; self.cat_expanded=False
        self._render_chips()
        if classes: self.cats.current(0); self.load_cat()
        self.status.config(text="加载中…")
    def _render_chips(self):
        for w in self.chips_frame.winfo_children(): w.destroy()
        names=getattr(self,"cat_names",[]) or []
        if not names: return
        per=10; limit=len(names) if self.cat_expanded else min(len(names),per*2)
        cur=self.cats.current()
        for i,name in enumerate(names[:limit]):
            b=tk.Button(self.chips_frame,text=name,relief="flat",padx=8,pady=2,
                        bg=self.ACCENT if i==cur else self.SURFACE,
                        fg="#ffffff" if i==cur else self.FG,
                        command=lambda i=i:(self.cats.current(i),self._render_chips(),self.load_cat()))
            b.grid(row=i//per,column=i%per,padx=3,pady=3,sticky="w")
        if len(names)>per*2:
            tk.Button(self.chips_frame,text="收起 ▲" if self.cat_expanded else "展开 ▼",relief="flat",padx=8,pady=2,
                      bg=self.SURFACE,fg=self.ACCENT,
                      command=lambda:(setattr(self,"cat_expanded",not self.cat_expanded),self._render_chips())
                      ).grid(row=(limit-1)//per+1,column=0,padx=3,pady=3,sticky="w")
    def load_cat(self):
        self._cat_label=self.cats.get(); self._refresh_current()
        tid=self.cat_ids[self.cats.current()]
        self._cat_tid=tid; self._cat_spider=self.spider; self._cat_pg=1
        self.status.config(text="加载中…")
        self.run_async(lambda:self.spider.categoryContent(tid,1,False,{}),self.on_list)
    def delete_search_hist(self):
        kw=self.kw.get().strip()
        hist=[h for h in self.read_cfg().get("search_hist",[]) if h!=kw]
        self.save_cfg(search_hist=hist); self.kw["values"]=hist; self.kw.set("")
        self.status.config(text="已删除这条搜索历史" if kw else "搜索框是空的")
    def search(self):
        kw=self.kw.get().strip()
        if not kw: return
        hist=[kw]+[h for h in self.read_cfg().get("search_hist",[]) if h!=kw]
        self.save_cfg(search_hist=hist[:20]); self.kw["values"]=hist[:20]
        if any(i["kind"]=="remote" for i in self.source_items):
            if self.spider:
                self.status.config(text=f"远程接口兜底当前站源搜索：{self.source_box.get()}")
                self.run_async(lambda:call_search(self.spider,kw),self.on_list)
            else:
                self.status.config(text="先在下拉框选一个站源")
        elif self.source_files:
            self.multi_search()
        elif self.spider:
            self.run_async(lambda:call_search(self.spider,kw),self.on_list)
        else:
            self.status.config(text="先打开一个PY源")
    def multi_search(self):
        kw=self.kw.get().strip()
        if not kw:
            self.status.config(text="先输入片名再多源搜索"); return
        if any(i["kind"]=="remote" for i in self.source_items):
            if self.spider:
                name=self.source_box.get()
                self.status.config(text=f"远程接口兜底当前站源搜索：{name}")
                self.run_async(lambda:call_search(self.spider,kw),self.on_list)
            else:
                self.status.config(text="先在下拉框选一个站源")
            return
        files=list(self.source_files)
        if not files:
            self.status.config(text="先点「源目录」选PY文件夹，再多源搜索"); return
        self.status.config(text=f"多源搜索中 0/{len(files)}，找到0条")
        def one(path):
            # 安卓.so源在Windows加载会弹损坏映像框,多源搜索直接跳过不加载
            try:
                txt=open(path,encoding="utf-8",errors="ignore").read()
                if ".so" in txt and ("ctypes" in txt or "CDLL" in txt or "tdlib" in txt):
                    return []
                if "java.jclass" in txt or "from java" in txt:
                    return []
            except Exception: pass
            spider=load_spider(path)
            r=call_search(spider,kw)
            out=[]
            for v in (r.get("list") or [])[:20]:
                if not isinstance(v,dict) or not v.get("vod_name"): continue
                item=dict(v); item["_spider"]=spider
                item["_source"]=os.path.splitext(os.path.basename(path))[0]
                out.append(item)
            return out
        self.vods=[]; self.render_wall()
        def work():
            found=[]; done=0; failed=0
            pool=ThreadPoolExecutor(max_workers=min(8,len(files)))
            futs={pool.submit(one,p):p for p in files}
            try:
                for fut in as_completed(futs,timeout=30):
                    done+=1
                    try:
                        items=fut.result(); found.extend(items)
                    except Exception:
                        items=[]; failed+=1
                    self._ui(lambda items=items,d=done,n=len(found):
                        self.on_multi_progress(items,d,len(files),n))
            except Exception:
                failed+=len(files)-done
            pool.shutdown(wait=False,cancel_futures=True)
            def rank(v):
                name=str(v.get("vod_name",""))
                return (0 if name==kw else 1 if kw in name else 2,
                        str(v.get("_source","")),name)
            found.sort(key=rank)
            self._ui(lambda:self.on_multi_list(found,len(files),failed))
        threading.Thread(target=work,daemon=True).start()
    def on_multi_progress(self,items,done,total,n):
        self.vods.extend(items); self.render_wall()
        self.status.config(text=f"多源搜索中 {done}/{total}，找到{n}条，先回的已上榜可双击")
    def on_multi_list(self,found,total,failed):
        self.vods=found; self._page=0; self.show_wall(); self.render_wall()
        self.status.config(text=f"多源{total}个源找到{len(found)}条"
            +(f"，{failed}个源没回" if failed else "")+"，单击看详情")
    def on_list(self,r):
        if isinstance(r,Exception): self._err_status("列表加载失败",r); return
        self.vods=r.get("list") or []; self._page=0; self._shown=30
        if not hasattr(self,"_cat_pg"): self._cat_pg=1
        self.show_wall(); self.render_wall(); self._refresh_current(len(self.vods))
        self.status.config(text="已加载，单击看详情")
        try: self._cat_pagecount=int(r.get("pagecount") or 1)
        except Exception: self._cat_pagecount=1
        self.page_label.config(text=f"第{self._cat_pg}/{self._cat_pagecount}页 · 本页{len(self.vods)}个")
    def detail(self,idx=None):
        if idx is None or not (0<=idx<len(self.vods)): return
        vod=self.vods[idx]; vid=vod.get("vod_id")
        spider=vod.get("_spider") or self.spider
        self.detail_spider=spider
        if vod.get("vod_tag")=="folder":
            self.run_async(lambda:spider.categoryContent(vid,"1",False,{}),self.on_list); return
        if vod.get("live"):
            self.on_play((vid,{})); return
        def work():
            r=spider.detailContent([vid])
            if not r.get("list") and vod.get("vod_name"):
                sr=call_search(spider,vod["vod_name"])
                for item in sr.get("list",[]):
                    r=spider.detailContent([item["vod_id"]])
                    if r.get("list"): break
            return r
        self.run_async(work,self.on_detail)
    def on_detail(self,r):
        if isinstance(r,Exception): self._err_status("详情加载失败",r); return
        if not r.get("list"): self.status.config(text="详情为空，换一条试试"); return
        v=r["list"][0]; self.detail_vod=v
        self.detail_title.config(text=str(v.get("vod_name") or ""))
        self.info.delete("1.0","end")
        self.info.insert("end",f"{v.get('vod_name','')} {v.get('vod_year','')} {v.get('vod_area','')}\n{v.get('vod_actor','')}\n{v.get('vod_content','')}")
        self.load_poster(v.get("vod_pic"))
        self.lines["values"]=(v.get("vod_play_from") or "").split("$$$")
        self.lines.current(0); self.show_eps()
        if self.eps:
            watch=self.read_cfg().get("watch",{}) or {}
            ep=min(int(watch.get(v.get("vod_name"),0) or 0),len(self.eps)-1)
            self.eplist.selection_set(ep); self.play()
    def load_poster(self,url):
        if not url or url.startswith("data:"): return
        def work():
            import requests,io
            from PIL import Image
            data=requests.get(url,timeout=10).content
            img=Image.open(io.BytesIO(data)).convert("RGB"); img.thumbnail((170,240))
            return img
        def done(img):
            if isinstance(img,Exception): return
            try:
                from PIL import ImageTk
                photo=ImageTk.PhotoImage(img)
                self._poster_img=photo; self.poster.config(image=photo,text="",width=170,height=240)
            except Exception: pass
        self.run_async(work,done)
    def show_eps(self):
        v=self.detail_vod
        if not v: return
        idx=self.lines.current(); self.play_from=self.lines.get()
        eps=(v.get("vod_play_url") or "").split("$$$")[idx].split("#")
        self.eps=[]; self.ep_names=[]; self.eplist.delete(0,"end")
        for ep in eps:
            if "$" in ep:
                n,u=ep.split("$",1); self.eps.append(u); self.ep_names.append(n); self.eplist.insert("end",n)
        self.status.config(text=f"当前：{v.get('vod_name')} · {self.play_from} · {len(self.eps)}集")
    def play(self,skip_current=False):
        if getattr(self,"_auto_select",False): return
        i=self.eplist.curselection()
        if not i:
            if not getattr(self,"eps",None):
                self.status.config(text="先点一张海报开播，卡了再点换线"); return
            watch=self.read_cfg().get("watch",{}) or {}
            idx=min(int(watch.get((self.detail_vod or {}).get("vod_name"),0) or 0),len(self.eps)-1)
        else:
            idx=i[0]
        spider=getattr(self,"detail_spider",None) or self.spider
        self.play_token+=1
        watch=self.read_cfg().get("watch",{}) or {}
        title=(self.detail_vod or {}).get("vod_name","")
        if title:
            watch[title]=idx
            wl=[x for x in (self.read_cfg().get("watch_list") or []) if x!=title]
            self.save_cfg(watch=watch,watch_list=[title]+wl[:29])
        ctx={"token":self.play_token,"index":idx,"eps":list(self.eps),
             "names":list(self.ep_names),"spider":spider,"line":self.play_from,
             "title":(self.detail_vod or {}).get("vod_name","")}
        self.status.config(text=f"解析整表选集 0/{len(ctx['eps'])}，解析完把整表移给VLC...")
        vod=self.detail_vod or {}
        froms=(vod.get("vod_play_from") or "").split("$$$")
        urls=(vod.get("vod_play_url") or "").split("$$$")
        cur=self.lines.current()
        if skip_current and len(froms)>1:
            order=[(cur+1)%len(froms)]+[j for j in range(len(froms)) if j not in (cur,(cur+1)%len(froms))]
        else:
            order=[cur]+[j for j in range(len(froms)) if j!=cur] if froms else [0]
        def line_eps(j):
            eps=[]; names=[]
            if j<len(urls):
                for ep in urls[j].split("#"):
                    if "$" in ep:
                        n,u=ep.split("$",1); eps.append(u); names.append(n)
            return eps,names
        def go():
            last_err=None
            for j in order:
                line=froms[j] if j<len(froms) else ctx["line"]
                eps,names=line_eps(j)
                if not eps: eps,names=ctx["eps"],ctx["names"]
                k=min(idx,len(eps)-1)
                try:
                    r=spider.playerContent(line,eps[k],[])
                    if not (r.get("url") or eps[k]): raise ValueError("没取到播放地址")
                except Exception as e:
                    last_err=e
                    self._ui(lambda line=line:self.status.config(text=f"线路「{line}」不行，自动换下一条…"))
                    continue
                if j!=cur:
                    def switch(j=j,eps=eps,names=names,line=line):
                        self.lines.current(j); self.play_from=line
                        self.eps=list(eps); self.ep_names=list(names)
                        self.eplist.delete(0,"end")
                        for n in names: self.eplist.insert("end",n)
                        self.eplist.selection_set(min(idx,len(names)-1))
                        self.status.config(text=f"已自动换到线路「{line}」")
                    self._ui(switch)
                items=[{"idx":k,"url":normalize_url(r.get("url")) or eps[k],"header":r.get("header") or {},
                        "name":names[k] if k<len(names) else f"第{k+1}集"}]
                ctx["items"]=items; ctx["start_pos"]=0; ctx["line"]=line
                ctx["eps"]=eps; ctx["names"]=names; ctx["index"]=k
                ctx["pending"]=list(range(k+1,len(eps)))+list(range(0,k))  # 当前集后先补,下一集顺序才对
                return ([items[0]["url"]],items[0]["header"],ctx)
            raise last_err or ValueError("所有线路都没取到播放地址")
        self.run_async(go,self.on_play)
    def on_play(self,result):
        if isinstance(result,tuple):
            url,headers=result[0],result[1]
            ctx=result[2] if len(result)>2 else None
        else:
            url,headers,ctx=result,{},None
        if isinstance(url,Exception): self._err_status("播放失败",url); return
        if not url:
            self.status.config(text="没取到播放地址，换一集或换线路试试"); return
        base_dir=getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__)))
        has_vlc=any(os.path.exists(c) for c in [os.path.join(base_dir,"vlc","vlc.exe"),r"C:\Program Files\VideoLAN\VLC\vlc.exe"])
        player=None
        if not has_vlc:
            for cand in [r"C:\Program Files\mpv\mpv.exe",os.path.join(base_dir,"mpv.exe")]:
                if os.path.exists(cand): player=cand; break
        if player:
            if self.mpv_proc: self.mpv_proc.kill()
            wid=self.player_frame.winfo_id()
            args=[player,f"--wid={wid}","--keep-open=yes","--force-window=yes","--osc=yes","--hwdec=auto-safe","--cache=yes","--demuxer-max-bytes=500MiB",r"--input-ipc-server=\\.\pipe\pyplayer-mpv"]
            for k,v in headers.items(): args.append(f"--http-header-fields={k}: {v}")
            if ctx and ctx.get("items"): args.append(f"--playlist-start={ctx['start_pos']}")
            args.extend(url if isinstance(url,list) else [url])
            self.mpv_proc=subprocess.Popen(args)
            self.status.config(text="内嵌mpv播放中")
        else:
            for cand in [os.path.join(getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__))),"vlc","vlc.exe"),r"C:\Program Files\VideoLAN\VLC\vlc.exe",r"C:\Program Files\DAUM\PotPlayer\PotPlayerMini64.exe"]:
                if os.path.exists(cand):
                    files=url if isinstance(url,list) else [url]
                    if "vlc" in cand.lower():
                        if self.vlc_proc:
                            try: self.vlc_proc.kill(); self.vlc_proc.wait(timeout=3)
                            except Exception: pass
                        try: subprocess.run(["taskkill","/IM","vlc.exe","/F"],capture_output=True,timeout=5,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                        except Exception: pass
                        time.sleep(0.5)
                        port=None; args=[cand,"--video-filter=pause_click","--no-one-instance","--no-qt-recentplay","--no-playlist-autostart"]
                        if ctx and ctx.get("items"):
                            s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close()
                            vlc_pass=hashlib.md5(str(time.time()).encode()).hexdigest()[:12]
                            args+=["--extraintf=http","--http-host=127.0.0.1",f"--http-port={port}",f"--http-password={vlc_pass}","--playlist-autostart"]
                            files=[]  # 空启动，列表由HTTP清空后逐集加入，防旧列表恢复串台
                        self.vlc_proc=subprocess.Popen(args+files,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                        if port:
                            threading.Thread(target=self._vlc_full_playlist,args=(port,vlc_pass,ctx),daemon=True).start()
                            self.status.config(text=f"已开播{ctx['names'][ctx['index']]}，其余{len(ctx.get('pending',[]))}集后台补进VLC列表")
                        else:
                            self.status.config(text="VLC播放中")
                    else:
                        subprocess.Popen([cand]+files)
                        self.status.config(text="外部播放器播放中")
                    break
    def _write_playlist(self,ctx):
        path=os.path.join(app_dir(),"playlist.xspf")
        with open(path,"w",encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write('<playlist xmlns="http://xspf.org/ns/0/" xmlns:vlc="http://www.videolan.org/vlc/playlist/ns/0/" version="1"><trackList>\n')
            for it in ctx["items"]:
                f.write("<track>")
                f.write(f"<location>{html.escape(str(it['url']))}</location>")
                f.write(f"<title>{html.escape(ctx['title']+' '+it['name'])}</title>")
                h=it.get("header") or {}; opts=[]
                if h.get("User-Agent"): opts.append("http-user-agent="+h["User-Agent"])
                if h.get("Referer"): opts.append("http-referrer="+h["Referer"])
                if opts:
                    f.write('<extension application="http://www.videolan.org/vlc/playlist/0">')
                    for o in opts: f.write(f"<vlc:option>{html.escape(o)}</vlc:option>")
                    f.write("</extension>")
                f.write("</track>\n")
            f.write("</trackList></playlist>\n")
        return path
    def _vlc_full_playlist(self,port,password,ctx):
        http=None
        try:
            for _ in range(30):
                if ctx["token"]!=self.play_token: return
                try: http=VlcHttp(port,password); break
                except Exception: time.sleep(0.5)
            if not http: return
            try: http._get("/status.xml?command=pl_empty")
            except Exception: pass
            for it in ctx["items"]:
                try: http.enqueue(redir_url(it["url"],ctx["title"]+" "+it["name"]),ctx["title"]+" "+it["name"],it.get("header") or {})
                except Exception: pass
            ids=[]
            for _ in range(20):
                if ctx["token"]!=self.play_token: return
                try: ids=http.playlist_ids()
                except Exception: ids=[]
                if len(ids)>=len(ctx["items"]): break
                time.sleep(0.5)
            if len(ids)>ctx["start_pos"]:
                http.play_id(ids[ctx["start_pos"]])
            spider=ctx.get("spider"); pending=ctx.get("pending",[])
            def resolve(jj):
                rr=spider.playerContent(ctx["line"],ctx["eps"][jj],[])
                return jj,normalize_url(rr.get("url")) or ctx["eps"][jj],rr.get("header") or {}
            found={}
            if pending:
                with ThreadPoolExecutor(max_workers=min(4,len(pending))) as pool:
                    for fut in as_completed([pool.submit(resolve,jj) for jj in pending]):
                        try:
                            jj,u,h=fut.result(); found[jj]=(u,h)
                        except Exception: pass
            for jj in pending:
                if jj not in found: continue
                if ctx["token"]!=self.play_token: break
                u,h=found[jj]
                ep_name=ctx["names"][jj] if jj<len(ctx["names"]) else f"第{jj+1}集"
                title=ctx["title"]+" "+ep_name
                try:
                    http.enqueue(redir_url(u,title),title,h)
                    ctx["items"].append({"idx":jj,"url":u,"header":h,"name":ep_name})
                except Exception: pass
            for _ in range(20):
                if ctx["token"]!=self.play_token: break
                try: ids=http.playlist_ids()
                except Exception: ids=[]
                if len(ids)>=len(ctx["items"]): break
                time.sleep(0.3)
            pos=ctx["start_pos"]
            while ctx["token"]==self.play_token:
                time.sleep(2)
                try:
                    cur=http.current_id(); state,t=http.status()
                except Exception:
                    break
                if cur in ids:
                    new_pos=ids.index(cur)
                    if new_pos!=pos and new_pos<len(ctx["items"]):
                        pos=new_pos; it=ctx["items"][pos]
                        self._ui(lambda i=it["idx"],n=it["name"]:self._mark_episode(i,n,ctx))
                if state=="stopped" and pos>=len(ctx["items"])-1:
                    break
        except Exception:
            pass
    def _mark_episode(self,idx,name,ctx):
        self._auto_select=True
        try:
            self.eplist.selection_clear(0,"end"); self.eplist.selection_set(idx); self.eplist.see(idx)
        except Exception: pass
        self.after(300,lambda:setattr(self,"_auto_select",False))
        watch=self.read_cfg().get("watch",{}) or {}
        if ctx.get("title"):
            watch[ctx["title"]]=idx
            wl=[x for x in (self.read_cfg().get("watch_list") or []) if x!=ctx["title"]]
            self.save_cfg(watch=watch,watch_list=[ctx["title"]]+wl[:29])
        self.status.config(text=f"自动下一集：{ctx['title']} · {name}（{idx+1}/{len(ctx['eps'])}）")

if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[1]=="--batch":
        import batch_test; sys.argv=["batch_test.py",sys.argv[2]]; batch_test.main()
    else:
        app=App()
        if len(sys.argv)>1 and sys.argv[1].lower().endswith(".py"):
            app.after(500,lambda:app.load_source(sys.argv[1],record=True))
        elif len(sys.argv)>1:
            media=[p for p in sys.argv[1:] if p.lower().endswith(MEDIA_EXTS)]
            if media: app.after(500,lambda:app.play_local_files(media))
        app.mainloop()