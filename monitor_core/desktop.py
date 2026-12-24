"""Ventana propia para Imaquina Print en Windows, sin abrir el navegador."""
import logging, os, sys, threading, multiprocessing
from pathlib import Path

def main():
 if len(sys.argv)==3 and sys.argv[1]=='--lan-capture-helper':
  from lan_capture_helper import run
  raise SystemExit(run(sys.argv[2]))
 from installer import ensure_installed
 if ensure_installed():return
 __import__("desktop_responsiveness").configure()
 import webview
 mutex=None
 if os.name=='nt':
  import ctypes
  from ctypes import wintypes
  create=ctypes.windll.kernel32.CreateMutexW;create.argtypes=[wintypes.LPVOID,wintypes.BOOL,wintypes.LPCWSTR];create.restype=wintypes.HANDLE
  mutex=create(None,False,'Local\\ImaquinaPrintDesktop')
  if ctypes.windll.kernel32.GetLastError()==183:
   ctypes.windll.user32.MessageBoxW(None,'Imaquina Print ya está abierto. Usa la ventana existente y pulsa Conectar iPhone.','Imaquina Print',0x40)
   return
 import bridge
 from desktop_audio import DesktopAudio
 from recording_destinations import DesktopRecordingApi
 logging.basicConfig(filename=bridge.DATA/'aplicacion.log',level=logging.WARNING,format='%(asctime)s %(levelname)s %(message)s')
 # Do not log FlashForge SDK messages: some firmware errors contain connection details.
 logging.getLogger('flashforge').setLevel(logging.CRITICAL)
 bridge.TOKEN=bridge.desktop_token()
 try:server=bridge.ThreadingHTTPServer(('0.0.0.0',8765),bridge.Handler)
 except OSError:
  if os.name=='nt':
   import ctypes
   ctypes.windll.user32.MessageBoxW(None,'El puerto 8765 ya está ocupado. Cierra la otra ventana de Imaquina Print o el servicio de PowerShell y vuelve a abrir la aplicación.','Imaquina Print',0x10)
   return
 threading.Thread(target=bridge.loop_thread,daemon=True).start()
 threading.Thread(target=server.serve_forever,daemon=True).start()
 url=f'http://127.0.0.1:{server.server_port}/?access={bridge.TOKEN}'
 webview.settings['ALLOW_DOWNLOADS']=True
 audio=DesktopAudio(lambda:dict(bridge.vision.INCIDENTS));audio.start()
 webview.create_window('Imaquina Print · Taller 3D',url,width=1380,height=900,min_size=(800,600),background_color='#101419',text_select=True,js_api=DesktopRecordingApi(audio,bridge))
 try:webview.start(gui='edgechromium',private_mode=True)
 finally:
  __import__('video_recording').shutdown(bridge)
  __import__('lan_reception').shutdown(bridge)
  audio.stop();server.shutdown();server.server_close();bridge.LOOP.call_soon_threadsafe(bridge.LOOP.stop)
  if mutex:
   close=ctypes.windll.kernel32.CloseHandle;close.argtypes=[wintypes.HANDLE];close(mutex)
if __name__=='__main__':
 multiprocessing.freeze_support()
 try:main()
 except Exception:
  if os.name=='nt':
   import ctypes
   ctypes.windll.user32.MessageBoxW(None,'No se pudo abrir Imaquina Print. Verifica que esté instalado Microsoft Edge WebView2 Runtime y vuelve a ejecutar el instalador de Imaquina Print.','Imaquina Print',0x10)
  else:raise
