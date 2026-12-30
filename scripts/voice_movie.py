"""Encode timestamped screenshots and synthetic application input/output from phase3_render."""
import argparse
import json
from pathlib import Path
import subprocess

from imageio_ffmpeg import get_ffmpeg_exe

root=Path(__file__).resolve().parents[1]
cli=argparse.ArgumentParser()
cli.add_argument('session',type=Path)
a=cli.parse_args()
path=a.session.resolve()
if not path.is_relative_to(root/'tmp') or not path.name.startswith('voice-ui-'):
    cli.error('Use the disposable directory printed by the Phase 3 browser suite.')
t=json.loads((path/'timing.json').read_text())
frames=sorted((path/'frames').glob('*.jpg'))
timeline=[]
for i,file in enumerate(frames):
    at=int(file.stem)
    dt=int(frames[i+1].stem)-at if i+1<len(frames) else 250
    timeline.extend([f"file 'frames/{at:07}.jpg'",f"duration {dt/1000:.3f}"])
timeline.append(timeline[-2])
(path/'frames.txt').write_text('\n'.join(timeline),encoding='ascii')
start=int(frames[0].stem)
offset=lambda k:max(0,round(t[k]-start))
mix=(f"[1:a]adelay={offset('inputAt')}:all=1[q];"
     f"[2:a]atempo={float(t['rate'])},volume=0.85,adelay={offset('outputAt')}:all=1,"
     f"atrim=end={offset('stopAt')/1000}[a];[q][a]amix=inputs=2:normalize=0[out]")
subprocess.run([get_ffmpeg_exe(),'-v','error','-y','-f','concat','-i','frames.txt',
                '-i','input.wav','-i','output.wav','-filter_complex',mix,'-map','0:v','-map','[out]',
                '-vf','fps=20,format=yuv420p','-c:v','libx264','-threads','2','-crf','19','-preset','fast',
                '-c:a','aac','-movflags','+faststart',str(root/'renders/Phase3-Voice.mp4')],
               cwd=path,check=True)
print(len(frames),'browser captures with synchronized synthetic input and answer, ms',offset('stopAt'))
