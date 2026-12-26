# -*- coding: utf-8 -*-
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import importlib.util, threading, html, queue, subprocess, shutil, os, sys, json, socket, inspect, hashlib, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse, unquote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 预导入站源PY常用库，确保打包进exe，动态加载的PY才不会缺模块（如文才的uuid）
for _m in ("uuid","base64","random","gzip","zlib","lzma","hmac","ssl","struct","tempfile",
           "pprint","colorsys","collections","xml.etree.ElementTree","sqlite3","pathlib",
           "glob","bisect","binascii","traceback","string","secrets","difflib","ast",
           "zipfile","copy","datetime","urllib.request","urllib.error","http.cookiejar",
           "http.server","concurrent.futures","html.parser","pyquery"):
    try: __import__(_m)
    except Exception: pass


def load_spider(path,ext=""):
    """每个源独立模块名，避免多源搜索时互相覆盖。"""
    tag=hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]
    spec=importlib.util.spec_from_file_location("userspider_"+tag,path)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    spider=mod.Spider()
    if isinstance(ext,(dict,list)): ext=json.dumps(ext,ensure_ascii=False)
    try: spider.init(ext or "")
    except Exception: pass
    return spider


MEDIA_EXTS=(".mp4",".mkv",".avi",".mov",".webm",".ts",".m2ts",".mts",".flv",".wmv",
            ".mpg",".mpeg",".rmvb",".rm",".3gp",".m4v",".mp3",".flac",".wav",".m4a",".aac",".ogg")

def app_dir():
    return os.path.dirname(os.path.abspath(sys.argv[0]))

_UA_OK={}
def fetch_remote(url):
    """取远程PY/JSON，全自动UA：接口默认okhttp、PY默认python-requests，
    403时按主流UA轮询兜底；同一域名成功过的UA记住，下次直接用。"""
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
    """蜂蜜配置常带//注释，剥掉注释和尾逗号再解析。"""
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

def cache_remote_py(url,data=None):
    """远程PY下载到播放器旁remote_py缓存，每次重新取，服务器更新即生效。"""
    if data is None: data=fetch_remote(url).content
    if b"class Spider" not in data:
        raise ValueError("远程地址返回的不是PY站源脚本")
    name=unquote(os.path.basename(urlparse(url).path)) or "remote.py"
    name=re.sub(r'[<>:"/\\|?*]',"_",name)
    if not name.lower().endswith(".py"): name+=".py"
    folder=os.path.join(app_dir(),"remote_py"); os.makedirs(folder,exist_ok=True)
    path=os.path.join(folder,hashlib.md5(url.encode("utf-8")).hexdigest()[:12]+"_"+name)
    tmp=path+".tmp"
    with open(tmp,"wb") as f: f.write(data)
    os.replace(tmp,path)
    return path

def resolve_ext(ext,base_url):
    if isinstance(ext,str) and ext.startswith(("./","../","/")):
        return urljoin(base_url,ext)
    return ext or ""

class VlcHttp:
    """VLC网页控制接口：跳集、查进度。不开控制台黑窗口。"""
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
        super().__init__(); self.title("PY影视播放器"); self.geometry("1100x700")
        self.spider=None; self.vods=[]; self.eps=[]
        self._ui_queue=queue.Queue(); self.after(100,self._poll_ui)
        self.top=top=ttk.Frame(self); top.pack(fill="x",pady=6)
        ttk.Button(top,text="打开PY/视频",command=self.open_py).pack(side="left",padx=6)
        ttk.Button(top,text="源目录",command=self.pick_source_dir).pack(side="left")
        self.source_box=ttk.Combobox(top,state="readonly",width=22); self.source_box.pack(side="left",padx=6)
        self.source_box.bind("<<ComboboxSelected>>",lambda e:self.on_source_selected())
        ttk.Label(top,text="历史").pack(side="left",padx=(6,0))
        self.history_box=ttk.Combobox(top,state="readonly",width=30); self.history_box.pack(side="left",padx=6)
        self.history_box.bind("<<ComboboxSelected>>",lambda e:self.on_history_selected())
        ttk.Button(top,text="删除历史",command=self.delete_history).pack(side="left")
        self.history_items=[]; self._pending_remote=None
        self.source_files=[]; self.source_items=[]
        try:
            import windnd
            windnd.hook_dropfiles(self,func=self.on_drop)
        except Exception: pass
        self.kw=ttk.Entry(top,width=30); self.kw.pack(side="left",padx=6)
        self.kw.bind("<Return>",lambda e:self.search())
        ttk.Button(top,text="搜索",command=self.search).pack(side="left")
        ttk.Button(top,text="多源搜索",command=self.multi_search).pack(side="left",padx=6)
        ttk.Button(top,text="批量检测文件夹",command=self.batch).pack(side="left",padx=6)
        ttk.Button(top,text="全屏",command=self.fullscreen).pack(side="left",padx=6)
        self.status=ttk.Label(top,text="先打开一个PY源"); self.status.pack(side="left",padx=10)
        self.remote_frame=ttk.Frame(self); self.remote_frame.pack(fill="x",padx=6)
        ttk.Label(self.remote_frame,text="别名").pack(side="left")
        self.remote_alias=ttk.Entry(self.remote_frame,width=14); self.remote_alias.pack(side="left",padx=6)
        ttk.Label(self.remote_frame,text="远程接口/PY链接").pack(side="left")
        self.remote_url=ttk.Entry(self.remote_frame); self.remote_url.pack(side="left",fill="x",expand=True,padx=6)
        self.remote_url.bind("<Return>",lambda e:self.load_remote())
        ttk.Button(self.remote_frame,text="加载远程",command=self.load_remote).pack(side="left")
        ttk.Button(self.remote_frame,text="清除记录",command=self.clear_remote_record).pack(side="left",padx=(6,0))
        ttk.Button(self.remote_frame,text="查看接口",command=self.view_remote_config).pack(side="left",padx=(6,0))
        self.load_config()
        self.cats=ttk.Combobox(self,state="readonly"); self.cats.pack(fill="x",padx=6)
        self.cats.bind("<<ComboboxSelected>>",lambda e:self.load_cat())
        self.mid=mid=ttk.Frame(self); mid.pack(fill="both",expand=True,padx=6,pady=6)
        # 海报墙：分类/搜索结果以海报卡片网格渲染，可滚动，单击进详情
        self.wall_frame=ttk.Frame(mid); self.wall_frame.pack(side="left",fill="both",expand=True)
        self.wall_canvas=tk.Canvas(self.wall_frame,highlightthickness=0)
        wall_sb=ttk.Scrollbar(self.wall_frame,orient="vertical",command=self.wall_canvas.yview)
        self.wall_canvas.configure(yscrollcommand=wall_sb.set)
        wall_sb.pack(side="right",fill="y"); self.wall_canvas.pack(side="left",fill="both",expand=True)
        self.wall_inner=ttk.Frame(self.wall_canvas)
        self._wall_win=self.wall_canvas.create_window((0,0),window=self.wall_inner,anchor="nw")
        self.wall_inner.bind("<Configure>",lambda e:self.wall_canvas.configure(scrollregion=self.wall_canvas.bbox("all")))
        self.wall_canvas.bind("<Configure>",self._wall_resized)
        self.wall_canvas.bind_all("<MouseWheel>",self._wall_wheel)
        self._wall_gen=0; self._wall_cols=0; self._img_cache={}; self._card_imgs=[]
        self.eplist=tk.Listbox(mid,width=45); self.eplist.pack(side="left",fill="both",expand=True,padx=6)
        self.eplist.bind("<<ListboxSelect>>",lambda e:self.play())
        self.poster=ttk.Label(mid,text="海报"); self.poster.pack(side="left",padx=6)
        self.info=tk.Text(self,height=4); self.info.pack(fill="x",padx=6)
        self.lines=ttk.Combobox(self,state="readonly"); self.lines.pack(fill="x",padx=6)
        self.lines.bind("<<ComboboxSelected>>",lambda e:self.show_eps())
        self.player_frame=tk.Frame(self,bg="black",height=320); self.player_frame.pack(fill="x",padx=6,pady=6)
        self.progress=ttk.Scale(self,from_=0,to=100,orient="horizontal",command=self.on_seek_bar)
        self.progress.pack(fill="x",padx=6)
        self.time_label=ttk.Label(self,text="00:00 / 00:00"); self.time_label.pack()
        ctl=ttk.Frame(self); ctl.pack(fill="x",padx=6,pady=4); self.ctl=ctl
        self.after(1000,self.poll_progress)
        for label,cmd in [("⏯暂停/继续",self.pause),("⏹停止",self.stop),("⏮上一集",lambda:self.step_ep(-1)),("⏭下一集",lambda:self.step_ep(1)),("⏪-10秒",lambda:self.seek(-10)),("⏩+10秒",lambda:self.seek(10)),("🔊音量+",lambda:self.vol(10)),("🔉音量-",lambda:self.vol(-10))]:
            ttk.Button(ctl,text=label,command=cmd).pack(side="left",padx=3)
        self.mpv_proc=None; self.vlc_proc=None; self.play_token=0
        self.ep_names=[]; self.detail_vod=None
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
        if getattr(self,"_fs",False):
            self._fs=False; self.attributes("-fullscreen",False)
            self.top.pack(fill="x",pady=6); self.remote_frame.pack(fill="x",padx=6); self.cats.pack(fill="x",padx=6)
            self.mid.pack(fill="both",expand=True,padx=6,pady=6); self.lines.pack(fill="x",padx=6)
            self.player_frame.pack(fill="x",padx=6,pady=6)
        else:
            self._fs=True
            for w in (self.top,self.remote_frame,self.cats,self.mid,self.lines): w.pack_forget()
            self.player_frame.pack(fill="both",expand=True,padx=0,pady=0)
            self.attributes("-fullscreen",True)
            self.bind("<Escape>",lambda e:self.fullscreen()); self.update_idletasks()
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
        # 工作线程只进队列，界面更新统一回主线程，避免Tk跨线程报错/卡死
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
                self.after(100,lambda p=path:self.load_source(p)); return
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
        if h.get("kind")=="dir": return "📁 "+str(h.get("value") or "")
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
            except Exception as e: messagebox.showerror("目录打开失败",repr(e))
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
    def load_config(self):
        cfg=self.read_cfg()
        hist=cfg.get("histories")
        if isinstance(hist,list) and hist:
            self.history_items=[h for h in hist if isinstance(h,dict) and h.get("kind") in ("dir","remote") and h.get("value")][:10]
        else:
            self.history_items=[]
            if cfg.get("source_dir"): self.history_items.append({"kind":"dir","value":cfg["source_dir"],"alias":""})
            if cfg.get("remote_url"): self.history_items.append({"kind":"remote","value":cfg["remote_url"],"alias":""})
            if self.history_items: self.save_cfg(histories=self.history_items)
        self._refresh_history_box()
        if self.history_items:
            h=self.history_items[0]
            if h["kind"]=="dir":
                try: self.set_source_dir(h["value"])
                except Exception: pass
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
    def load_source_item(self,item):
        self._remember_source(item)
        if item["kind"]=="remote":
            self.load_remote_py(item["url"],item.get("ext",""),item["name"])
        else:
            self.load_source(item["path"],item.get("ext",""))
    def load_source(self,path,ext=""):
        if str(path).lower().startswith(("http://","https://")):
            self.load_remote_py(path,ext); return
        try:
            self.spider=load_spider(path,ext)
        except Exception as e:
            messagebox.showerror("加载失败",repr(e)); return
        self.status.config(text="加载分类中...")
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
            except Exception as e: messagebox.showerror("打开失败",str(e))
        else:
            self.status.config(text="还没有加载过远程接口，先点加载远程")
    def load_remote(self,url=None,alias=None):
        if url is None:
            url=self.remote_url.get().strip().strip('"').strip("'")
            alias=self.remote_alias.get().strip()
        if not url.lower().startswith(("http://","https://")):
            self.status.config(text="远程地址要以http://或https://开头"); return
        self._pending_remote=(url,alias or "")
        self.status.config(text="读取远程接口中...")
        def work():
            r=fetch_remote(url); data=r.content; final=r.url
            text=decode_text(data).lstrip("\ufeff \r\n\t")
            if urlparse(final).path.lower().endswith(".py") or "class Spider" in text:
                path=cache_remote_py(final,data)
                return ("py",final,load_spider(path))
            cfg=parse_config_text(text)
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
            messagebox.showerror("远程加载失败",repr(r)); self.status.config(text="远程加载失败"); return
        if self._pending_remote:
            self._add_history("remote",self._pending_remote[0],self._pending_remote[1])
            self._pending_remote=None
            self.remote_url.delete(0,"end"); self.remote_alias.delete(0,"end")
            self.save_cfg(remote_url="")
        if r[0]=="py":
            self.spider=r[2]; self.status.config(text="远程PY已下载，加载分类中...")
            spider=self.spider
            def work():
                try: live=spider.liveContent("")
                except Exception: live=""
                if live and "#EXTM3U" in str(live): return {"live":live}
                return spider.homeContent(False)
            self.run_async(work,self.on_home); return
        _,final,items,skipped=r
        self.source_context="remote:"+final
        self.source_items=items; self.source_files=[]
        self.source_box["values"]=[i["name"] for i in items]
        if items:
            i=self._remembered_index(self.source_context,items)
            self.source_box.current(i)
            self.status.config(text=f"远程接口读到{len(items)}个PY站源，自动加载{items[i]['name']}"
                +(f"（跳过{skipped}个非PY站源）" if skipped else ""))
            self.load_source_item(items[i])
        else:
            self.source_box.set("接口里没有PY站源")
            self.status.config(text="远程接口里没有PY站源")
    def load_remote_py(self,url,ext="",name=""):
        # PY的UA写死python-requests（fetch_remote自动模式），不跟接口UA走
        self.status.config(text=f"下载远程PY中：{name or url}")
        def work():
            spider=load_spider(cache_remote_py(url),ext)
            try: live=spider.liveContent("")
            except Exception: live=""
            home={"live":live} if live and "#EXTM3U" in str(live) else spider.homeContent(False)
            return (spider,home)
        def done(r):
            if isinstance(r,Exception):
                messagebox.showerror("远程PY加载失败",repr(r)); self.status.config(text="远程PY加载失败"); return
            self.spider=r[0]; self.on_home(r[1])
        self.run_async(work,done)
    def open_py(self):
        path=filedialog.askopenfilename(filetypes=[
            ("PY脚本和音视频","*.py "+" ".join("*"+e for e in MEDIA_EXTS)),
            ("Python","*.py"),("音视频"," ".join("*"+e for e in MEDIA_EXTS)),("所有文件","*.*")])
        if not path: return
        if path.lower().endswith(MEDIA_EXTS): self.play_local_files([path])
        else: self.load_source(path)

    def _wall_resized(self,e):
        self.wall_canvas.itemconfigure(self._wall_win,width=e.width)
        cols=max(1,e.width//132)
        if cols!=self._wall_cols:
            self._wall_cols=cols
            if getattr(self,"vods",None): self.render_wall()
    def _wall_wheel(self,e):
        try: self.wall_canvas.yview_scroll(int(-e.delta/120),"units")
        except Exception: pass
    def render_wall(self):
        self._wall_gen+=1; gen=self._wall_gen
        for w in self.wall_inner.winfo_children(): w.destroy()
        self._card_imgs=[]
        cols=self._wall_cols or 4
        jobs=[]
        for i,v in enumerate(self.vods):
            card=ttk.Frame(self.wall_inner,width=124,height=196,relief="groove",borderwidth=1)
            card.grid(row=i//cols,column=i%cols,padx=4,pady=4,sticky="n")
            card.grid_propagate(False)
            name=str(v.get("vod_name") or "")
            src=f"[{v['_source']}] " if v.get("_source") else ""
            img=tk.Label(card,text=name[:12],bg="#dddddd",width=15,height=9,wraplength=104)
            img.pack(padx=4,pady=4)
            title=ttk.Label(card,text=src+name,wraplength=112,anchor="center",justify="center")
            title.pack(fill="x",padx=2)
            sub=str(v.get("vod_remarks") or v.get("vod_year") or "")
            if sub: ttk.Label(card,text=sub[:16],foreground="#666666").pack()
            for w in (card,img,title):
                w.bind("<Button-1>",lambda e,idx=i:self.detail(idx))
            pic=v.get("vod_pic")
            if pic and not str(pic).startswith("data:"): jobs.append((img,str(pic)))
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
                im.thumbnail((112,150))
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
                        photo=im if not hasattr(im,"thumbnail") else ImageTk.PhotoImage(im)
                        self._card_imgs.append(photo)
                        label.config(image=photo,text="",width=112,height=150)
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
            self.render_wall()
            self.status.config(text=f"直播{len(self.vods)}个频道，单击播放")
            return
        if isinstance(r,Exception): messagebox.showerror("错误",str(r)); return
        classes=r.get("class") or []
        self.cat_ids=[c.get("type_id") for c in classes]
        self.cats["values"]=[c.get("type_name") for c in classes]
        if classes: self.cats.current(0); self.load_cat()
        self.status.config(text="已加载")
    def load_cat(self):
        tid=self.cat_ids[self.cats.current()]
        self.status.config(text="加载列表...")
        self.run_async(lambda:self.spider.categoryContent(tid,1,False,{}),self.on_list)
    def search(self):
        kw=self.kw.get().strip()
        if kw and self.spider: self.run_async(lambda:call_search(self.spider,kw),self.on_list)
        elif kw: self.status.config(text="先打开一个PY源，或用多源搜索")
    def multi_search(self):
        kw=self.kw.get().strip()
        if not kw:
            self.status.config(text="先输入片名再多源搜索"); return
        if any(i["kind"]=="remote" for i in self.source_items):
            # 远程接口不连取多个PY防封禁，点多源自动兜底当前站源单源搜索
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
            # 最多8个源并行；哪个先回哪个先上榜，总等30秒，慢源超时丢掉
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
            # 片名完全一致排最前，其次包含关键词；同级按源名稳定排序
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
        self.vods=found; self.render_wall()
        self.status.config(text=f"多源{total}个源找到{len(found)}条"
            +(f"，{failed}个源没回" if failed else "")+"，单击看详情")
    def on_list(self,r):
        if isinstance(r,Exception): messagebox.showerror("错误",str(r)); return
        self.vods=r.get("list") or []
        self.render_wall()
        self.status.config(text=f"{len(self.vods)}条，单击看详情")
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
        if isinstance(r,Exception): messagebox.showerror("详情错误",repr(r)); return
        if not r.get("list"): messagebox.showerror("错误",f"详情为空: {r}"); return
        v=r["list"][0]; self.detail_vod=v
        self.info.delete("1.0","end")
        self.info.insert("end",f"{v.get('vod_name','')} {v.get('vod_year','')} {v.get('vod_area','')}\n{v.get('vod_actor','')}\n{v.get('vod_content','')}")
        self.load_poster(v.get("vod_pic"))
        self.lines["values"]=(v.get("vod_play_from") or "").split("$$$")
        self.lines.current(0); self.show_eps(); return
        eps=(v.get("vod_play_url") or "").split("$$$")[0].split("#")
        self.eps=[]
        self.eplist.delete(0,"end")
        for ep in eps:
            if "$" in ep:
                n,u=ep.split("$",1); self.eps.append(u); self.eplist.insert("end",n)
        self.status.config(text=f"{v.get('vod_name')} {len(self.eps)}集，单击播放")
    def load_poster(self,url):
        if not url or url.startswith("data:"): return
        def work():
            import requests,io
            from PIL import Image,ImageTk
            data=requests.get(url,timeout=10).content
            img=Image.open(io.BytesIO(data)); img.thumbnail((160,220))
            return ImageTk.PhotoImage(img)
        def done(photo):
            if not isinstance(photo,Exception):
                self._poster_img=photo; self.poster.config(image=photo,text="")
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
    def play(self):
        if getattr(self,"_auto_select",False): return
        i=self.eplist.curselection()
        if not i: return
        idx=i[0]
        spider=getattr(self,"detail_spider",None) or self.spider
        self.play_token+=1
        ctx={"token":self.play_token,"index":idx,"eps":list(self.eps),
             "names":list(self.ep_names),"spider":spider,"line":self.play_from,
             "title":(self.detail_vod or {}).get("vod_name","")}
        self.status.config(text=f"解析整表选集 0/{len(ctx['eps'])}，解析完把整表移给VLC...")
        def go():
            key=(id(self.detail_vod),ctx["line"],tuple(ctx["eps"]))
            cache=getattr(self,"_playlist_cache",None)
            if cache and cache[0]==key and time.time()-cache[2]<1800:
                items=cache[1]
            else:
                def one(j):
                    r=spider.playerContent(ctx["line"],ctx["eps"][j],[])
                    u=r.get("url") or ctx["eps"][j]
                    if not u: raise ValueError("没取到播放地址")
                    return {"idx":j,"url":u,"header":r.get("header") or {},
                            "name":ctx["names"][j] if j<len(ctx["names"]) else f"第{j+1}集"}
                found={}; done=0
                with ThreadPoolExecutor(max_workers=min(4,len(ctx["eps"]))) as pool:
                    futs={pool.submit(one,j):j for j in range(len(ctx["eps"]))}
                    for fut in as_completed(futs):
                        done+=1
                        self._ui(lambda d=done:self.status.config(
                            text=f"解析整表选集 {d}/{len(ctx['eps'])}，解析完把整表移给VLC..."))
                        try: found[futs[fut]]=fut.result()
                        except Exception: pass
                items=[found[j] for j in sorted(found)]
                self._playlist_cache=(key,items,time.time())
            start=next((p for p,it in enumerate(items) if it["idx"]==idx),None)
            if start is None: raise ValueError("点选的这一集没取到播放地址")
            ctx["items"]=items; ctx["start_pos"]=start
            return ([it["url"] for it in items],items[start]["header"],ctx)
        self.run_async(go,self.on_play)
    def on_play(self,result):
        if isinstance(result,tuple):
            url,headers=result[0],result[1]
            ctx=result[2] if len(result)>2 else None
        else:
            url,headers,ctx=result,{},None
        if isinstance(url,Exception): messagebox.showerror("错误",str(url)); return
        if not url:
            messagebox.showerror("错误","没取到播放地址"); return
        base_dir=getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__)))
        has_vlc=any(os.path.exists(c) for c in [os.path.join(base_dir,"vlc","vlc.exe"),r"C:\Program Files\VideoLAN\VLC\vlc.exe"])
        player=None
        if not has_vlc:  # VLC解码更稳且能自动下一集，有VLC就优先VLC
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
                            try: self.vlc_proc.kill()
                            except Exception: pass
                        port=None; args=[cand,"--video-filter=pause_click","--no-one-instance"]
                        if ctx and ctx.get("items"):
                            s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close()
                            vlc_pass=hashlib.md5(str(time.time()).encode()).hexdigest()[:12]
                            args+=["--extraintf=http","--http-host=127.0.0.1",f"--http-port={port}",f"--http-password={vlc_pass}","--playlist-autostart"]
                            files=[self._write_playlist(ctx)]
                        self.vlc_proc=subprocess.Popen(args+files,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                        if port:
                            threading.Thread(target=self._vlc_full_playlist,args=(port,vlc_pass,ctx),daemon=True).start()
                            self.status.config(text=f"整表{len(ctx['items'])}集已移给VLC，从{ctx['names'][ctx['index']]}开始播")
                        else:
                            self.status.config(text="VLC播放中")
                    else:
                        subprocess.Popen([cand]+files)
                        self.status.config(text="外部播放器播放中")
                    break
    def _write_playlist(self,ctx):
        """整表选集写成XSPF移给VLC，打开即展开，集名和请求头都带上。"""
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
        """VLC整表已就位，跳到点选集开播，并跟随集数变化。走网页接口，无黑窗口。"""
        http=None
        try:
            for _ in range(30):
                if ctx["token"]!=self.play_token: return
                try: http=VlcHttp(port,password); break
                except Exception: time.sleep(0.5)
            if not http: return
            ids=[]
            for _ in range(20):
                if ctx["token"]!=self.play_token: return
                try: ids=http.playlist_ids()
                except Exception: ids=[]
                if len(ids)>=len(ctx["items"]): break
                time.sleep(0.5)
            if len(ids)>ctx["start_pos"]:
                http.play_id(ids[ctx["start_pos"]])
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
        self.status.config(text=f"自动下一集：{ctx['title']} · {name}（{idx+1}/{len(ctx['eps'])}）")

if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[1]=="--batch":
        import batch_test; sys.argv=["batch_test.py",sys.argv[2]]; batch_test.main()
    else:
        app=App()
        if len(sys.argv)>1 and sys.argv[1].lower().endswith(".py"):
            app.after(500,lambda:app.load_source(sys.argv[1]))
        elif len(sys.argv)>1:
            media=[p for p in sys.argv[1:] if p.lower().endswith(MEDIA_EXTS)]
            if media: app.after(500,lambda:app.play_local_files(media))
        app.mainloop()
