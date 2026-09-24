"""Real GUI proof for fresh-namespace Python execution and failure recovery."""
from __future__ import annotations
import json, os, shutil, socket, subprocess, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; EXE=Path('/Applications/KLayout/klayout.app/Contents/MacOS/klayout')
def req(i,m,p,n):
 with socket.create_connection((i['host'],i['port']),5) as s:
  s.sendall((json.dumps({'v':1,'id':n,'token':i['token'],'method':m,'params':p})+'\n').encode()); return json.loads(s.recv(8*1024*1024))
def timed_out_request(i):
 s=socket.create_connection((i['host'],i['port']),5); s.settimeout(.1)
 s.sendall((json.dumps({'v':1,'id':'slow','token':i['token'],'method':'run_python','params':{'binding_id':i['binding'],'code':'import time; time.sleep(0.5); result=7'}})+'\n').encode())
 try: s.recv(100)
 except TimeoutError: pass
 finally: s.close()
def main():
 d=Path(tempfile.mkdtemp(prefix='klayout-live-python-proof-')); p=None
 try:
  import sys; sys.path.insert(0,str(ROOT/'src')); from klayout_live_mcp.installer import install_bridge; install_bridge(d)
  import sys; sys.path.insert(0, str(ROOT)); sd=d/'sessions'; from scripts.gui_check import private_config; cfg=private_config(d)
  e=dict(os.environ,KLAYOUT_HOME=str(d),KLAYOUT_LIVE_MCP_SESSION_DIR=str(sd)); p=subprocess.Popen([str(EXE),'-e','-z','-c',str(cfg)],env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  end=time.monotonic()+20
  while time.monotonic()<end and not list(sd.glob('*.json')): time.sleep(.1)
  i=json.loads(next(sd.glob('*.json')).read_text()); n=req(i,'new_document',{},'n')['result']; b=n['binding_id']
  ok=req(i,'run_python',{'binding_id':b,'code':'print("hello")\nresult={"answer": 42}'},'ok'); assert ok['ok'] and ok['result']['result']['answer']==42
  fail=req(i,'run_python',{'binding_id':b,'code':'print("before")\nraise ValueError("bad")'},'fail'); assert not fail['ok'], fail
  fresh=req(i,'run_python',{'binding_id':b,'code':'result="result" not in globals()'},'fresh'); assert fresh['ok'] and fresh['result']['result'] is True
  i['binding']=b; timed_out_request(i); time.sleep(.8)
  status=req(i,'get_request_status',{'id':'slow'},'status'); assert status['ok'] and status['result']['outcome']=='completed'
  again=req(i,'run_python',{'binding_id':b,'code':'result=8'},'again'); assert again['ok'] and again['result']['result']==8
  print(json.dumps({'ok':True,'namespace_reset':True,'failure_recovered':True})); return 0
 finally:
  if p:
   p.terminate()
   try: p.wait(5)
   except subprocess.TimeoutExpired: p.kill(); p.wait()
  shutil.rmtree(d,ignore_errors=True)
if __name__=='__main__': raise SystemExit(main())
