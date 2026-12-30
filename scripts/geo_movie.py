"""Encode the timed Chrome screencast frames recorded locally by phase4_render."""
from pathlib import Path
import subprocess
from imageio_ffmpeg import get_ffmpeg_exe

root=Path(__file__).resolve().parents[1]
source=Path((root/'tmp/p4-session.txt').read_text()).resolve()
if source.parent!=root/'tmp' or not source.name.startswith('geo-ui-'):raise ValueError('Unexpected frame path')
frames=sorted(int(p.stem) for p in source.glob('*.jpg') if p.stem.isdigit())
if len(frames)<2:raise ValueError('Missing frames')
timeline=[]
for t,u in zip(frames,frames[1:]):
    timeline.extend([f"file '{t}.jpg'",f"duration {(u-t)/1000:.3f}"])
timeline.append(f"file '{frames[-1]}.jpg'")
(source/'geo-frames.txt').write_text('\n'.join(timeline),encoding='ascii')
subprocess.run([get_ffmpeg_exe(),'-loglevel','error','-y','-f','concat','-i','geo-frames.txt',
    '-vf','fps=20,format=yuv420p','-c:v','libx264','-threads','2','-crf','21','-preset','veryfast',
    str(root/'renders/Phase4-map.mp4')],cwd=source,check=True)
print(len(frames),'frames over',(frames[-1]-frames[0])/1000,'seconds')
