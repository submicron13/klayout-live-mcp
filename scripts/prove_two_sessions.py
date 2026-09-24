"""Verify independent installed sessions and stale-process discovery filtering."""
import os
import subprocess
import tempfile
import time
from pathlib import Path
from gui_check import private_config
from klayout_live_mcp.installer import install_bridge
from klayout_live_mcp.client import BridgeClient
from klayout_live_bridge.discovery import list_records


def main():
    with tempfile.TemporaryDirectory(prefix='klayout-live-two-') as temporary:
        root=Path(temporary)
        sessions=root/'sessions'
        children=[]
        try:
            for i in range(2):
                profile=root/str(i)
                profile.mkdir()
                install_bridge(profile)
                env=dict(os.environ,KLAYOUT_HOME=str(profile),KLAYOUT_LIVE_MCP_SESSION_DIR=str(sessions))
                executable=env.get('KLAYOUT_EXECUTABLE','/Applications/KLayout/klayout.app/Contents/MacOS/klayout')
                children.append(subprocess.Popen([executable,'-e','-z','-c',str(private_config(profile))],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            deadline=time.monotonic()+20
            records=[]
            while time.monotonic()<deadline:
                records=list_records(sessions)
                if len(records)==2: break
                time.sleep(.1)
            assert len(records)==2, 'two bridges did not start'
            assert len({r['session_id'] for r in records})==2
            assert len({r['port'] for r in records})==2
            for r in records:
                c=BridgeClient(r['host'],r['port'],r['token'],session_id=r['session_id'])
                assert c.ping()['session_id']==r['session_id']
            children[0].terminate()
            try:
                children[0].wait(timeout=5)
            except subprocess.TimeoutExpired:
                children[0].kill()
                children[0].wait()
            remaining=list_records(sessions)
            assert len(remaining)==1 and remaining[0]['pid']==children[1].pid
            print('TWO_SESSIONS_OK')
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                    try: child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill(); child.wait()

if __name__=='__main__': main()
