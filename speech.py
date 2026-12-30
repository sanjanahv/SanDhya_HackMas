from threading import Lock
import wave,io,re
from fastapi import HTTPException
from fastapi.responses import Response
guard=Lock()
voice=None
def speak(body:dict):
 global voice
 text=str(body.get('text','')).strip()[:440]
 if not text:raise HTTPException(400,'No answer')
 text=re.sub(r'BDA-(\d+)',lambda m:'B D A '+' '.join(m[1]),text).replace('•',', ').replace('m²',' square metres')
 with guard:
  if voice is None:
   from piper_tts import PiperVoice
   from model_assets import verify_file
   voice=PiperVoice.load(verify_file('language/en_US-lessac-medium.onnx'))
  buf=io.BytesIO()
  with wave.open(buf,'wb') as stream:voice.synthesize_wav(text,stream)
 return Response(buf.getvalue(),media_type='audio/wav',headers={'Cache-Control':'no-store'})
