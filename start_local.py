"""Start the local development desk and check both HTTP routes."""
import argparse
from pathlib import Path
import os
import socket
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--cached-only",action="store_true", help="Use only previously retrieved real prices")
    parser.add_argument("--backend-port",type=int,default=8001)
    parser.add_argument("--frontend-port",type=int,default=3002)
    parser.add_argument("--skip-warmup",action="store_true")
    parser.add_argument("--check",action="store_true",help="Smoke-test and stop")
    args=parser.parse_args()
    def available(port, exclude=None):
        with socket.socket() as sock:
            try:
                if port == exclude:
                    raise OSError("Port already selected")
                sock.bind(("127.0.0.1",port))
            except OSError:
                sock.bind(("127.0.0.1",0))
                print(f"Port {port} unavailable. Using {sock.getsockname()[1]} instead.",flush=True)
            return sock.getsockname()[1]
    args.backend_port=available(args.backend_port)
    args.frontend_port=available(args.frontend_port,args.backend_port)
    env=os.environ.copy()
    if args.cached_only:
        env["DESK_CACHE_ONLY"]="1"
    env["DESK_API_URL"]=f"http://127.0.0.1:{args.backend_port}"
    if not args.skip_warmup:
        warmup=[sys.executable,"-m","desk.warmup"]
        if args.cached_only: warmup.append("--cached-only")
        subprocess.run(warmup,cwd=ROOT/"backend",env=env,check=True)
    if not (ROOT/"frontend"/"node_modules"/"next"/"dist"/"bin"/"next").is_file():
        raise SystemExit("Install frontend dependencies using npm install in frontend.")
    logs=ROOT/"runtime"/"logs"
    logs.mkdir(parents=True,exist_ok=True)
    processes=[]
    files=[]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def launch(name,cmd,cwd):
        log=(logs/(name+".log")).open("w",encoding="utf-8")
        files.append(log)
        child=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
        processes.append(child)
    def wait_for(url):
        for _ in range(25):
            if any(child.poll() is not None for child in processes):
                raise RuntimeError("A server exited; inspect runtime/logs.")
            try:
                with opener.open(url,timeout=2) as response:
                    if response.status==200:
                        print("HTTP ready:",url,flush=True)
                        return
            except OSError:
                time.sleep(1)
        raise RuntimeError(f"Unable to reach {url}; inspect runtime/logs.")
    try:
        launch("backend",[sys.executable,"-m","uvicorn","desk.api:app","--host","127.0.0.1","--port",str(args.backend_port)],ROOT/"backend")
        wait_for(env["DESK_API_URL"]+"/api/health")
        launch("frontend",["node","node_modules/next/dist/bin/next","dev","--webpack","--hostname","127.0.0.1","--port",str(args.frontend_port)],ROOT/"frontend")
        url=f"http://127.0.0.1:{args.frontend_port}"
        wait_for(url+"/api/health")
        wait_for(url+"/")
        wait_for(url+"/dashboard")
        if args.cached_only:
            wait_for(url+"/api/preview?company_id=RELIANCE")
        print(f"Open {url}/dashboard",flush=True)
        if not args.check:
            print("Keep this terminal open. Ctrl+C stops the servers.",flush=True)
            while all(child.poll() is None for child in processes):
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for child in reversed(processes):
            if child.poll() is None:
                child.terminate()
        for child in processes:
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired: child.kill()
        for log in files: log.close()


if __name__=="__main__":
    main()
