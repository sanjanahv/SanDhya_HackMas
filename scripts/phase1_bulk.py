"""Disposable restart probe. No live storage, network or existing photography."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))

def stage(folder):
    assert folder.resolve().parent == (BASE/'tmp').resolve() and folder.name.startswith('v3-bulk-')
    os.environ.update(FLOW_DATA=str(folder), PYTHON_DOTENV_DISABLED="1", FLOW_CLOUD_DAILY_CALLS="0",
                      FLOW_MODE="demo", FLOW_TEST_MEMORY="0")
    import server
    import jobs
    from starlette.datastructures import UploadFile
    def upload(i):
        im = Image.new('RGB',(620+i*5,210+i),('white','ivory','lightyellow')[i%3])
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf" if os.name=="nt" else "DejaVuSans.ttf",80+i%10)
        ImageDraw.Draw(im).text((24,50),f'SITE {145+i}',fill='black',font=font)
        buf = io.BytesIO()
        im.save(buf,'PNG')
        raw = buf.getvalue()
        info = dict(server.inspect(raw),site='pending',client='0',address='Test')
        return server.add(UploadFile(io.BytesIO(raw)),json.dumps(info))
    if sys.argv[1]=='enqueue':
        with ThreadPoolExecutor(max_workers=30) as pool:
            keys = list(pool.map(upload,range(30)))
        assert len(set(keys))==30
        (folder/'keys.json').write_text(json.dumps(keys))
        assert server.db.execute("select count(*) from upload_jobs where status='running'").fetchone()[0]
        # Simulate abrupt shutdown only in this disposable child.
        os._exit(23)
    if sys.argv[1]=='recover':
        jobs.recover()
        keys = json.loads((folder/'keys.json').read_text())
        for k in keys:
            if k in jobs.tasks:
                jobs.tasks[k].result(timeout=120)
        assert all(jobs.status(k)=='indexed' for k in keys)
        print('Recovered rows',len(server.rows()),flush=True)
        key = upload(0)
        jobs.tasks[key].result()
        assert jobs.status(key)=='duplicate'
        try:
            server.check(UploadFile(io.BytesIO(b'not an image')),'{}')
        except server.HTTPException as exc:
            assert exc.status_code==400
        else:
            raise AssertionError("invalid input accepted")
    else:
        records = server.rows()
        assert len(records)==30
        expected = {f"SITE {i}" for i in range(145,175)}
        found = {line['text'] for m,_ in records for line in m['features']['ocr']['lines']}
        print('Exact synthetic signs',len(expected & found),'/30')
        result = server.ask(dict(q='Find the photograph with site number 145'))
        assert result.get('photos') and '145' in str(result['photos'][0]['evidence']['matched'])
        assert server.db.execute('pragma integrity_check').fetchone()[0]=='ok'
        print("PASS offline search after restart, duplicate, invalid image, integrity")

if __name__=='__main__':
    if len(sys.argv)>1:
        stage(Path(sys.argv[2]))
    else:
        folder = Path(tempfile.mkdtemp(dir=BASE/'tmp',prefix='v3-bulk-'))
        start = time.perf_counter()
        for mode in ('enqueue','recover','search'):
            p = subprocess.run([sys.executable,__file__,mode,str(folder)],timeout=720)
            assert p.returncode==(23 if mode=='enqueue' else 0), (mode,p.returncode)
        print("Total seconds",round(time.perf_counter()-start,2))
