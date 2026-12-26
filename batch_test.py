# -*- coding: utf-8 -*-
"""批量测试PY源: 加载->分类->列表->详情->起播地址探活, 输出报告.csv
用法: python batch_test.py 脚本文件夹 [随机数量]
"""
import os,sys,csv,random,importlib.util,urllib.request,concurrent.futures,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))

def probe(url):
    if not url or not url.startswith('http'): return False,'无地址'
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Range':'bytes=0-1023'})
        with urllib.request.urlopen(req,timeout=10) as r:
            data=r.read(1024)
            return (r.status in (200,206) and len(data)>0), f'HTTP{r.status} {len(data)}B'
    except Exception as e:
        return False,str(e)[:80]

def test_one(path):
    name=os.path.basename(path)
    try:
        spec=importlib.util.spec_from_file_location('sp_'+name,path)
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        s=mod.Spider()
        try: s.init('')
        except Exception: pass
        home=s.homeContent(False)
        classes=home.get('class') or []
        if not classes: return name,'失效','无分类'
        cat=s.categoryContent(classes[0].get('type_id'),1,False,{})
        lst=cat.get('list') or home.get('list') or []
        if not lst: return name,'失效','无列表'
        detail=s.detailContent([lst[0].get('vod_id')])
        if not detail.get('list'): return name,'失效','无详情'
        v=detail['list'][0]
        play_from=(v.get('vod_play_from') or '').split('$$$')[0]
        ep=(v.get('vod_play_url') or '').split('$$$')[0].split('#')[0]
        if '$' not in ep: return name,'失效','无选集'
        r=s.playerContent(play_from,ep.split('$',1)[1],[])
        url=r.get('url') or ''
        ok,msg=probe(url)
        return name,('有效' if ok else '失效'),f"{v.get('vod_name','')} {msg}"
    except Exception as e:
        return name,'失效',str(e)[:120]

def main():
    folder=sys.argv[1] if len(sys.argv)>1 else '.'
    files=[os.path.join(folder,f) for f in os.listdir(folder) if f.endswith('.py')]
    if len(sys.argv)>2:
        random.shuffle(files); files=files[:int(sys.argv[2])]
    rows=[]; total=len(files); done=0
    print(f'开始测试 {total} 个脚本...',flush=True)
    log=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'测试日志.txt'),'w',encoding='utf-8')
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        for row in ex.map(test_one,files):
            done+=1
            line=f'[{done}/{total}] {row[0]} {row[1]} {row[2]}'
            print(line,flush=True); log.write(line+'\n'); log.flush()
            rows.append(row)
    log.close()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'报告.csv'),'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f); w.writerow(['脚本','状态','说明']); w.writerows(rows)
    print('完成,报告.csv')

if __name__=='__main__': main()
