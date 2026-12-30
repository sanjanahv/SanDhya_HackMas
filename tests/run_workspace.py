"""Run from repo root after npm run build. All records are disposable."""
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

def main():
    if not Path('dist/index.html').is_file():
        raise SystemExit('Run npm run build first')
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        os.environ.update(FLOW_DATA=folder,FLOW_TEST_MEMORY='1',FLOW_MODE='demo',
                          PYTHON_DOTENV_DISABLED='1',FLOW_TEST_PORT=str(port),
                          OPENAI_API_KEY='',GOOGLE_CLIENT_ID='',GOOGLE_MAPS_BROWSER_KEY='',
                          FLOW_CLOUD_DAILY_CALLS='0')
        import uvicorn
        from server import app
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            limit=time.monotonic()+15
            while not server.started:
                if not thread.is_alive() or time.monotonic()>limit:raise RuntimeError('Server startup failed')
                time.sleep(.05)
            subprocess.run(['node','tests/workspace.mjs'],check=True)
        finally:
            server.should_exit=True
            thread.join(5)

if __name__=='__main__':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    main()
