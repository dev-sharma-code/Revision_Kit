"""Local setup for the Finder/Script Editor launcher and optional CLI."""
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
import venv
import webbrowser

ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)

def config():
    path=ROOT/".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
                continue
            key,val=line.split("=",1)
            if key.strip() in {"AI_MODE","AI_API_KEY","AI_BASE_URL","AI_CHAT_MODEL","AI_EMBED_MODEL","ACCESS_CODE","DB_PATH","AI_MIN_SIMILARITY"}:
                os.environ.setdefault(key.strip(),val.strip().strip('"').strip("'"))

def start():
    config()
    host,port="127.0.0.1",int(os.getenv("REVISION_PORT","8765"))
    url=f"http://{host}:{port}"
    try:
        with urllib.request.urlopen(url+"/api/session",timeout=1) as response:
            import json
            if {"mode","vector_backend","max_mb"}<=json.load(response).keys():
                webbrowser.open(url);return
    except Exception:
        pass
    env=ROOT/".venv"
    py=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if not py.exists(): venv.EnvBuilder(with_pip=True).create(env)
    marker=env/".revision-deps"
    requirements=(ROOT/"requirements.txt").read_text()+(ROOT/"requirements-vector.txt").read_text()
    if not marker.exists() or marker.read_text()!=requirements:
        subprocess.check_call([str(py),"-m","pip","install","--disable-pip-version-check","-r","requirements.txt"])
        subprocess.call([str(py),"-m","pip","install","--disable-pip-version-check","-r","requirements-vector.txt"])
        marker.write_text(requirements)
    log=ROOT/"revisionkit.log"
    with log.open("ab") as handle:
        server=subprocess.Popen([str(py),"-m","uvicorn","backend.main:app","--host",host,"--port",str(port)],
                                stdout=handle,stderr=subprocess.STDOUT,start_new_session=True)
    for _ in range(60):
        if server.poll() is not None: raise RuntimeError("Server could not start. See revisionkit.log.")
        try:
            with urllib.request.urlopen(url+"/health",timeout=.4) as res:
                if res.status==200: webbrowser.open(url);return
        except Exception:
            time.sleep(.25)
    raise RuntimeError("The server did not start in time. See revisionkit.log.")

if __name__=="__main__":
    if sys.version_info < (3,10):
        raise SystemExit("Install Python 3.12 from python.org before opening Revision Kit.")
    start()
