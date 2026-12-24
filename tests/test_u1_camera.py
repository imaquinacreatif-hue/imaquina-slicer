"""033: la cámara de la U1 usa, como Fluidd, la transmisión que declara Moonraker; sin ella, la foto a 15 por segundo."""
import io,json,sys,threading,time,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'monitor_core')]
import u1_camera

def foto(n):
    from PIL import Image
    b=io.BytesIO();Image.new('RGB',(64,48),(n%256,n//2%256,80)).save(b,'JPEG');return b.getvalue()

class Hub:
    def __init__(s,p):
        s.p=p;s.stopped=threading.Event();s.condition=threading.Condition();s.used=time.monotonic();s.frame=None;s.updated=0;s.message='';s.response=None

class U1Camera(unittest.TestCase):
    def servidor(self,webcams,stream):
        pedidos=[]
        class H(BaseHTTPRequestHandler):
            def log_message(s,*a):pass
            def do_GET(s):
                path=s.path.split('?')[0];pedidos.append(path)
                if path=='/server/webcams/list':body=json.dumps(dict(result=dict(webcams=webcams))).encode();kind='application/json'
                elif path=='/webcam/stream.mjpg' and stream:
                    s.send_response(200);s.send_header('Content-Type','multipart/x-mixed-replace; boundary=x');s.end_headers()
                    try:
                        for i in range(400):
                            f=foto(i);s.wfile.write(b'--x\r\nContent-Type: image/jpeg\r\n\r\n'+f+b'\r\n');time.sleep(.04)
                    except OSError:pass
                    return
                elif path in ('/webcam/snapshot.jpg',u1_camera.NATIVE) and not (stream is None and path.startswith('/webcam')):body=foto(int(time.time()*100));kind='image/jpeg'
                else:s.send_error(404);return
                s.send_response(200);s.send_header('Content-Type',kind);s.send_header('Content-Length',str(len(body)));s.end_headers();s.wfile.write(body)
        srv=ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=srv.serve_forever,daemon=True).start();self.addCleanup(srv.shutdown)
        return srv.server_port,pedidos
    def lanzar(self,webcams,stream):
        import snapmaker_u1_camera as native
        u1_camera.install();port,pedidos=self.servidor(webcams,stream)
        hub=Hub(dict(id='u',ip='127.0.0.1',port=port,cameraOrigin=f'http://127.0.0.1:{port}/'))
        t=threading.Thread(target=native.run,args=(hub,),daemon=True);t.start();time.sleep(2.5);n=len(hub.frameTimes);hub.stopped.set();t.join(4)
        self.assertFalse(t.is_alive());return hub,n,pedidos
    def test_transmision_de_fluidd(self):
        hub,n,pedidos=self.lanzar([dict(name='case',service='webrtc-camerastreamer',stream_url='/webcam/webrtc',snapshot_url='/webcam/snapshot.jpg')],True)
        # 047: primero la foto más reciente (sin cola de vídeo); la transmisión continua queda de respaldo si la foto no responde.
        self.assertEqual((hub.sourceKind,hub.activeSourcePath),('snapshot-fallback','/webcam/snapshot.jpg'));self.assertGreater(n,25,'fotogramas en 2,5 s');self.assertNotIn(u1_camera.NATIVE,pedidos)
    def test_foto_a_los_fps_declarados(self):
        hub,n,_=self.lanzar([dict(service='mjpegstreamer-adaptive',snapshot_url='/webcam/snapshot.jpg',target_fps=15)],False)
        self.assertEqual(hub.activeSourcePath,'/webcam/snapshot.jpg');self.assertGreater(n,15)
    def test_sin_camaras_configuradas_usa_la_de_fabrica(self):
        hub,n,_=self.lanzar([],None);self.assertEqual(hub.activeSourcePath,u1_camera.NATIVE);self.assertGreater(n,10)
    def test_solo_direcciones_de_la_impresora(self):
        s,f,_=u1_camera.plan(dict(ip='10.0.0.2',port=7125),[dict(service='mjpegstreamer',stream_url='http://otro.example/a',snapshot_url='https://10.0.0.2/b')])
        self.assertEqual((s,f),([],['http://10.0.0.2:7125'+u1_camera.NATIVE]))
if __name__=='__main__':unittest.main(verbosity=2)
