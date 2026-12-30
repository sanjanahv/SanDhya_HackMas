"""Start a loopback server and open a dedicated project-local browser profile."""
from pathlib import Path
import threading, time, subprocess, urllib.request, os
import uvicorn

url='http://127.0.0.1:8767'
def browse():
    for _ in range(90):
        try:
            with urllib.request.urlopen(url+'/api/state',timeout=2) as response:
                if response.status==200:
                    break
        except OSError:
            time.sleep(1)
    else:
        return
    for path in (r'C:\Program Files\Google\Chrome\Application\chrome.exe',
                 r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'):
        if Path(path).is_file():
            profile=Path.cwd()/'tmp'/'FlowFilesAssistantBrowser'
            subprocess.Popen([path,f'--user-data-dir={profile}',f'--disk-cache-dir={profile / "Cache"}','--no-first-run','--no-default-browser-check',url])
            return
    print('Open '+url)

if __name__=='__main__':
    if not os.getenv('FLOW_NO_BROWSER'):
        threading.Thread(target=browse,daemon=True).start()
    uvicorn.run('server:app',host='127.0.0.1',port=8767)
