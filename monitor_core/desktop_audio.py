"""Windows sound output only. Does not acknowledge, pause or modify incidents."""
import io, math, struct, threading, wave

def alert_wave():
 # 065: alarma claramente más fuerte y marcada. Antes era un pitido suave (880 Hz, volumen ~20 %) fácil de no oír
 # junto a una impresora. Ahora son dos tonos descendentes (988→740 Hz) a mayor volumen: suena a alarma, no a aviso.
 # Vale para cualquier equipo. Solo cambia el sonido; la lógica de incidentes (cuándo y cuántas veces suena) no se toca.
 buffer=io.BytesIO();rate=22050;gain=.55
 tones=[(988.,.14),(0.,.04),(740.,.2)]
 with wave.open(buffer,'wb') as wav:
  wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(rate)
  samples=[]
  for freq,duration in tones:
   n=int(rate*duration)
   for i in range(n):
    t=i/rate;envelope=min(1,t/.008,(duration-t)/.008)
    val=0. if freq==0 else 32767*gain*envelope*math.sin(2*math.pi*freq*t)
    samples.append(struct.pack('<h',int(round(val))))
  wav.writeframes(b''.join(samples))
 return buffer.getvalue()

class DesktopAudio:
 def __init__(self,incidents,play=None):
  self.incidents=incidents;self.stop_event=threading.Event();self.last={};self.lock=threading.Lock();self.error=False
  self.wave=alert_wave()
  if play is None:
   try:
    import winsound
    play=lambda data:winsound.PlaySound(data,winsound.SND_MEMORY|winsound.SND_NODEFAULT)
   except ImportError:pass
  self.play=play
 def audio_status(self):return {'enabled':self.play is not None and not self.error,'native':True}
 def test_sound(self):
  threading.Thread(target=self.emit,daemon=True).start()
  return self.audio_status()
 def emit(self):
  if self.play is None:return False
  try:
   with self.lock:self.play(self.wave)
   self.error=False;return True
  except Exception:self.error=True;return False
 def tick(self):
  items=list(self.incidents().items());present={pid for pid,_ in items}
  self.last={pid:key for pid,key in self.last.items() if pid in present}
  for pid,item in items:
   if item.status!='alerting':continue
   key=(item.id,item.count)
   if self.last.get(pid)==key:continue
   if self.emit():self.last[pid]=key
 def run(self):
  while not self.stop_event.is_set():
   try:self.tick()
   except RuntimeError:pass  # Fleet may change while making the snapshot.
   self.stop_event.wait(.2)
 def start(self):
  threading.Thread(target=self.run,daemon=True).start()
 def stop(self):self.stop_event.set()

class DesktopAudioApi:
 """Only these two methods are available to the embedded page."""
 def __init__(self,audio):self._audio=audio
 def audio_status(self):return self._audio.audio_status()
 def test_sound(self):return self._audio.test_sound()
