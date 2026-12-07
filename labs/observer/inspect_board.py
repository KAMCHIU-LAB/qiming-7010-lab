from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import os
import secrets
import webbrowser
import threading
import time
import urllib.request
from cases import CAT, ROOT
from engine import ARCHIVE,atomic,execute,jsonbytes

class Debugger:
    def __init__(self):
        self.cv=threading.Condition()
        self.busy=False;self.mode="step";self.pending=False;self.budget=0;self.stopped=False
        self.events=[];self.keys=[];self.message="可选择项目开始";self.tmp=None;self.version=0

    def state(self):
        with self.cv:
            registers=None
            if self.tmp and self.events and self.pending:
                f=self.tmp/f"regs-{self.events[-1]['seq']}.txt"
                try:registers=dict(zip(("PC","SP","CPSR","R0","R1"),f.read_text().split()))
                except FileNotFoundError:pass
            return dict(registers=registers,busy=self.busy,mode=self.mode,pending=self.pending,events=self.events.copy(),
                        message=self.message,keys=self.keys.copy(),version=self.version)

    def start(self,keys,automatic):
        with self.cv:
            if self.busy:raise ValueError("已有项目在运行")
            self.busy=True;self.stopped=False;self.pending=False;self.budget=0;self.tmp=None
            self.keys=keys;self.events=[];self.mode="auto" if automatic else "step"
            self.message="正在连接板子、备份内存并装载程序";self.version+=1
        threading.Thread(target=self.run,daemon=True).start()

    def command(self,action):
        with self.cv:
            if not self.busy:raise ValueError("当前没有进行中的实板任务")
            if action=="stop":
                self.stopped=True
                if self.tmp is not None and self.tmp.exists():(self.tmp/"abort").touch()
                self.message="正在复原板子"
            elif action=="regs":
                if not self.pending or self.mode!="step" or self.tmp is None:raise ValueError("请先暂停在一个检查点")
                atomic(self.tmp/"regs-request",str(self.events[-1]["seq"]).encode())
            elif action=="step":
                if not self.pending or self.mode!="step" or self.budget:raise ValueError("请等下一个检查点")
                self.budget=1
            elif action=="pause":self.mode="step";self.budget=0
            elif action=="go":self.mode="auto";self.budget=0
            else:raise ValueError("未知操作")
            self.version+=1;self.cv.notify_all()

    def location(self,tmp):
        with self.cv:
            self.tmp=tmp
            if self.stopped:(tmp/"abort").touch()

    def event(self,e):
        with self.cv:
            self.events.append(e);self.pending=True;self.version+=1
            self.message="板上已提交检查点，等待放行";self.cv.notify_all()

    def gate(self,tmp,seq):
        started=time.monotonic()
        with self.cv:
            while not self.stopped:
                elapsed=time.monotonic()-started
                if elapsed>=165:
                    self.message="暂停时间已到，正在复原";self.stopped=True;break
                if self.mode=="auto" and elapsed>=.50:break
                if self.mode=="step" and self.budget>0:
                    self.budget-=1;break
                self.cv.wait(.10)
            self.pending=False;self.version+=1
            return not self.stopped

    def run(self):
        try:
            summaries=execute(self.keys,self.event,self.gate,self.location)
            msg="验收完成，实板已复原。"+("本次共 "+str(len(summaries))+" 项。" if len(summaries)>1 else next(iter(summaries.values())))
        except Exception as err:msg=str(err)
        with self.cv:
            self.busy=False;self.pending=False;self.tmp=None;self.message=msg;self.version+=1;self.cv.notify_all()

def latest(key):
    p=ARCHIVE/(key+".json")
    return json.loads(p.read_text()) if p.is_file() else None

def serve(no_open):
    dbg=Debugger();token=secrets.token_urlsafe(24)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,code,content,kind):
            self.send_response(code);self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(content)));self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff");self.end_headers()
            try:self.wfile.write(content)
            except (BrokenPipeError,ConnectionResetError):pass
        def obj(self,code,d):self.send(code,jsonbytes(d),"application/json; charset=utf-8")
        def do_GET(self):
            if self.headers.get("Host")!=self.server.addr:return self.obj(403,{})
            if self.path.partition("?")[0]=="/":return self.send(200,(ROOT/"window.html").read_text().replace("__TOKEN__",token).encode(),"text/html; charset=utf-8")
            if self.path=="/identity":return self.obj(200,{"project":"qiming-live-v1","root":str(ROOT)})
            if self.path=="/catalog":return self.obj(200,list(CAT.values()))
            if self.path=="/state":return self.obj(200,dbg.state())
            if self.path=="/summaries":
                reports = []
                for key in CAT:
                    report = latest(key)
                    if report:
                        reports.append({field: report[field] for field in ("name", "count", "summary")})
                return self.obj(200, reports)
            if self.path in ("/rtl.json","/neuron.vcd"):
                name,kind=("仿真验收.json","application/json; charset=utf-8") if self.path=="/rtl.json" else ("首个字模.vcd","application/octet-stream")
                f=ARCHIVE/"神经元仿真"/name
                if f.is_file():return self.send(200,f.read_bytes(),kind)
                return self.obj(404,{})
            key=self.path[len("/history/"):]
            if self.path.startswith("/history/") and key in CAT:return self.obj(200,latest(key))
            return self.obj(404,{})
        def do_POST(self):
            if self.headers.get("Host")!=self.server.addr or self.headers.get("X-Session")!=token:return self.obj(403,{})
            if self.headers.get("Origin") not in (None,"http://"+self.server.addr):return self.obj(403,{})
            try:
                size=int(self.headers.get("Content-Length",0))
                if not 1<=size<=1024:raise ValueError("请求无效")
                req=json.loads(self.rfile.read(size))
                if self.path=="/start":
                    k=req["key"]
                    if k!="all" and k not in CAT:raise ValueError("未知场景")
                    dbg.start(list(CAT) if k=="all" else [k],req.get("auto") is True)
                elif self.path=="/control":dbg.command(req["action"])
                else:return self.obj(404,{})
                self.obj(200,{"ok":True})
            except (KeyError,ValueError,TypeError) as e:self.obj(409,{"error":str(e)})
    cache=ARCHIVE/".session"
    cache.mkdir(parents=True,exist_ok=True)
    endpoint=cache/"endpoint.json"
    try:
        prev=json.loads(endpoint.read_text());port=int(prev["port"])
        prevurl=f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(prevurl+"/identity",timeout=.5) as response:identity=json.load(response)
        if identity.get("root")==str(ROOT) and identity.get("project")=="qiming-live-v1":
            if not no_open:webbrowser.open(prevurl)
            print(prevurl,flush=True);return
    except (OSError,ValueError,KeyError):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    port=server.server_address[1];server.addr=f"127.0.0.1:{port}"
    atomic(endpoint,jsonbytes(dict(port=port,pid=os.getpid())))
    url="http://"+server.addr; print("实板观察器 "+url,flush=True)
    if not no_open:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        if dbg.state()["busy"]:
            dbg.command("stop")
            with dbg.cv:dbg.cv.wait_for(lambda:not dbg.busy,timeout=45)
        server.server_close()
        if endpoint.exists() and json.loads(endpoint.read_text()).get("pid")==os.getpid():endpoint.unlink()

if __name__=="__main__":
    arg=argparse.ArgumentParser();arg.add_argument("--serve",action="store_true");arg.add_argument("--no-open",action="store_true")
    arg.add_argument("--case",choices=["all",*CAT],default="all");opt=arg.parse_args()
    if opt.serve:serve(opt.no_open)
    else:
        keys=list(CAT) if opt.case=="all" else [opt.case]
        for k,v in execute(keys,lambda e:print(f"{e['key']} #{e['step']}   {e['values']}",flush=True)).items():print(CAT[k]["name"],v)
