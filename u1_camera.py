"""033: cámara de la Snapmaker U1 como la muestra Fluidd.

Fluidd pregunta a Moonraker qué cámaras hay (/server/webcams/list) y abre directamente la transmisión configurada.
El Monitor, en cambio, pedía fotos sueltas cada 0,2-0,8 s, y de ahí el retraso. Aquí se hace lo mismo que Fluidd:
transmisión continua (MJPEG) y, si no la hay, la foto a los fotogramas por segundo que declara la cámara.
Sin órdenes de impresión, sin cambios en la impresora y sin modificar monitor_core (se sustituye su lector al arrancar).
"""
import http.client, json, threading, time, urllib.parse, urllib.request
from collections import deque

NATIVE='/server/files/camera/monitor.jpg'

def plan(p, rows):
    """(transmisiones, fotos, fps) de las cámaras configuradas, en orden; solo direcciones http de la propia impresora."""
    origin=p.get('cameraOrigin') or f"http://{p['ip']}/"
    streams,shots,fps=[],[],15
    def add(dest,value):
        if not isinstance(value,str) or not value.strip() or len(value)>500:return
        url=urllib.parse.urljoin(origin,value.strip())
        try:u=urllib.parse.urlsplit(url);u.port
        except ValueError:return
        if u.scheme=='http' and u.hostname==p['ip'] and not u.username and not u.password and url not in dest:dest.append(url)
    rows=[r for r in rows if isinstance(r,dict) and r.get('enabled',True)]
    # La cámara interna antes que la USB; con varias, la primera que Moonraker lista.
    for r in rows[:1]:
        service=str(r.get('service') or '');stream=str(r.get('stream_url') or '');shot=r.get('snapshot_url')
        if service in ('mjpegstreamer','mjpeg','uv4l-mjpeg'):add(streams,stream)
        base=urllib.parse.urlsplit(stream).path
        for end in ('/webrtc','/player','/stream.m3u8','/stream.h264'):
            if base.endswith(end):  # el mismo servicio ofrece la imagen como MJPEG
                add(streams,base[:-len(end)]+'/stream.mjpg');add(shots,base[:-len(end)]+'/snapshot.jpg')
        add(shots,shot)
        if isinstance(shot,str) and shot.endswith('/snapshot.jpg'):add(streams,shot[:-len('snapshot.jpg')]+'stream.mjpg')
        try:fps=max(1,min(30,int(r.get('target_fps') or 15)))
        except (TypeError,ValueError):pass
    add(shots,f"http://{p['ip']}:{p['port']}{NATIVE}")
    return streams,shots,fps

def pull_latest(hub,url,fps,p,alive,receive,message):
    """047: pide la foto más reciente al terminar la anterior (como mucho fps por segundo), por una sola conexión que se mantiene.
    Así el vídeo nunca se encola por el camino cuando la red no da para la transmisión continua. Devuelve cuántas imágenes recibió;
    tras 3 fallos seguidos vuelve para que el lector use la transmisión continua."""
    u=urllib.parse.urlsplit(url);conn=None;fails=0;good=0
    headers={'Accept':'image/jpeg','Cache-Control':'no-cache, no-store','Pragma':'no-cache'}
    if p.get('apiKey') and (u.port or 80)==p.get('port'):headers['X-Api-Key']=p['apiKey']
    try:
        while alive():
            started=time.monotonic()
            try:
                if conn is None:conn=http.client.HTTPConnection(u.hostname,u.port or 80,timeout=3);hub.response=conn
                conn.request('GET',(u.path or '/')+'?'+(u.query+'&' if u.query else '')+'cacheBust='+str(time.time_ns()),headers=headers)
                r=conn.getresponse();body=r.read(4000001)
                if r.status!=200 or len(body)>4000000 or not body.startswith(b'\xff\xd8') or not body.endswith(b'\xff\xd9'):raise ValueError('JPEG no válido')
                receive(body,'snapshot-fallback',url);fails=0;good+=1;hub.message=message
            except Exception:
                fails+=1
                try:conn and conn.close()
                except Exception:pass
                conn=None;hub.response=None
                if fails>=3:return good
            hub.stopped.wait(max(.0,1/max(1,fps)-(time.monotonic()-started)))
    finally:
        try:conn and conn.close()
        except Exception:pass
        hub.response=None
    return good


def latest_snapshots(p):
    """Direcciones de foto suelta del mismo servicio de cámara (mjpg-streamer/ustreamer: ?action=snapshot; camera-streamer:
    snapshot.jpg). Solo http de la propia impresora y sin credenciales en la dirección."""
    out=[]
    for url in (p.get('camera'),p.get('cameraReported')):
        if not url:continue
        try:u=urllib.parse.urlsplit(url);u.port
        except ValueError:continue
        if u.scheme!='http' or u.hostname!=p.get('ip') or u.username or u.password:continue
        q=urllib.parse.parse_qsl(u.query,keep_blank_values=True)
        if any(k=='action' and v=='stream' for k,v in q):cand=urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode([(k,'snapshot' if k=='action' else v) for k,v in q])))
        elif u.path.endswith('/stream.mjpg'):cand=urllib.parse.urlunsplit(u._replace(path=u.path[:-len('stream.mjpg')]+'snapshot.jpg'))
        elif u.path.endswith('/stream'):cand=urllib.parse.urlunsplit(u._replace(path=u.path[:-len('stream')]+'snapshot'))
        elif any(k=='action' and v=='snapshot' for k,v in q) or u.path.endswith(('/snapshot.jpg','/snapshot')):cand=url
        else:continue
        if cand not in out:out.append(cand)
    return out


def install_moonraker():
    """047: el mismo arreglo para cualquier impresora Klipper/Moonraker (Creator 5 Pro con OpenCreator y las que se registren):
    primero la foto más reciente; si no responde, el lector original (transmisión continua) sin cambios."""
    import moonraker_camera as mc, snapmaker_u1
    original=mc.MoonrakerCameraHub.run
    if getattr(original,'imaquina047',False):return
    def run(self):
        p=self.p
        if snapmaker_u1.matches(p) and not p.get('camera') and urllib.parse.urlsplit(p.get('cameraReported','')).path==NATIVE:return original(self)
        snaps=latest_snapshots(p)
        if snaps:
            self.frameTimes=deque(maxlen=180);self.framesReceived=0;self.distinctFrames=0;self.lastDistinct=0;self.reconnections=0;self.sourceKind=None
            def alive():return not self.stopped.is_set() and time.monotonic()-self.used<35
            def receive(frame,kind,url):
                with self.condition:
                    if frame!=self.frame:self.distinctFrames+=1;self.lastDistinct=time.time()
                    self.frame=frame;self.updated=time.time();self.framesReceived+=1;self.frameTimes.append(time.monotonic());self.sourceKind=kind
                    self.activeSourcePath=urllib.parse.urlsplit(url).path;self.condition.notify_all()
            pull_latest(self,snaps[0],15,p,alive,receive,'Imagen más reciente de la cámara (sin cola de vídeo)')
            if not alive():return
        return original(self)
    run.imaquina047=True
    mc.MoonrakerCameraHub.run=run


def install():
    install_moonraker()
    import snapmaker_u1_camera as native
    from creator_camera import newest_jpeg
    original=native.run
    if getattr(original,'imaquina033',False):return

    def run(hub):
        p=hub.p
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),native.NoRedirect())
        hub.frameTimes=deque(maxlen=180);hub.framesReceived=0;hub.distinctFrames=0;hub.lastDistinct=0;hub.reconnections=0;hub.sourceKind='snapshot-fallback'
        hub.u1MonitorState='starting'
        def alive():return not hub.stopped.is_set() and time.monotonic()-hub.used<35
        def request(url,accept):
            headers={'Accept':accept,'Cache-Control':'no-cache, no-store','Pragma':'no-cache'}
            if p.get('apiKey') and (urllib.parse.urlsplit(url).port or 80)==p.get('port'):headers['X-Api-Key']=p['apiKey']
            return urllib.request.Request(url,headers=headers)
        def receive(frame,kind,url):
            with hub.condition:
                if frame!=hub.frame:hub.distinctFrames+=1;hub.lastDistinct=time.time()
                hub.frame=frame;hub.updated=time.time();hub.framesReceived+=1;hub.frameTimes.append(time.monotonic());hub.sourceKind=kind
                hub.activeSourcePath=urllib.parse.urlsplit(url).path
                hub.message='U1: transmisión continua de la cámara' if kind=='multipart' else 'U1: imágenes JPEG periódicas recibidas'
                hub.condition.notify_all()
        try:
            with opener.open(request(f"http://{p['ip']}:{p['port']}/server/webcams/list",'application/json'),timeout=2) as r:
                rows=json.loads(r.read(200000)).get('result',{}).get('webcams',[])
        except Exception:rows=[]
        streams,shots,fps=plan(p,rows if isinstance(rows,list) else [])
        stop=threading.Event();keeper=None;retry=0;failures=0
        # 047: primero «la imagen más reciente, una tras otra». Medido en la U1 del usuario (solo lectura): la transmisión continua
        # (30 imágenes/s de ~114 KB, ~3,4 MB/s) no cabe en su red; el vídeo se encola por el camino e iba 3-6 s tarde, a 9 imágenes/s.
        # Pidiendo la foto más reciente al terminar la anterior: 9,5 imágenes/s y ~0,1 s de retraso; nunca hay cola. Si la foto no
        # responde, se vuelve a la transmisión continua (y se reintenta la foto cada 30 s).
        live=[u for u in shots if not u.endswith(NATIVE)];pull_retry=0
        try:
            while alive():
                if live and time.monotonic()>=pull_retry:
                    pull_latest(hub,live[0],fps,p,alive,receive,'U1: imagen más reciente de la cámara (sin cola de vídeo)')
                    if not alive():return
                    pull_retry=time.monotonic()+30
                if streams and time.monotonic()>=retry:
                    for url in streams:
                        if not alive():return
                        try:
                            with opener.open(request(url,'multipart/x-mixed-replace'),timeout=4) as response:
                                if 'multipart' not in response.headers.get('Content-Type','').lower():continue
                                hub.response=response;hub.reconnections+=1;buffer=b'';last=time.monotonic()
                                while alive():
                                    chunk=response.read1(65536)
                                    if not chunk:break
                                    buffer+=chunk;frame,buffer=newest_jpeg(buffer)  # solo la más nueva: nunca se acumula retraso
                                    if frame:receive(frame,'multipart',url);last=time.monotonic()
                                    if len(buffer)>8000000 or time.monotonic()-last>4:break
                        except Exception:hub.message='U1: reconectando la cámara'
                        finally:hub.response=None
                    retry=time.monotonic()+20
                started=time.monotonic();ok=False
                for url in shots:
                    if not alive():return
                    if url.endswith(NATIVE) and keeper is None:  # cámara de fábrica: hay que pedirle que se mantenga encendida
                        keeper=threading.Thread(target=native.monitor_loop,args=(hub,opener,stop),daemon=True);keeper.start()
                    try:
                        with opener.open(request(url+('&' if '?' in url else '?')+'cacheBust='+str(time.time_ns()),'image/jpeg'),timeout=2) as response:
                            hub.response=response;body=response.read(4000001)
                        if len(body)>4000000 or not body.startswith(b'\xff\xd8') or not body.endswith(b'\xff\xd9'):raise ValueError('JPEG no válido')
                        if body!=hub.frame:receive(native.jpeg(body),'snapshot-fallback',url)
                        elif time.time()-hub.updated>=5:hub.message='U1: esperando una captura nueva de la cámara'
                        ok=True;shots=[url,*[v for v in shots if v!=url]];break
                    except Exception:pass
                    finally:hub.response=None
                failures=0 if ok else failures+1
                if not ok:hub.message='U1: esperando la cámara; reintento automático'
                hub.stopped.wait(max(.01,1/fps-(time.monotonic()-started)) if ok else min(3,.5*failures))
        finally:stop.set()
    run.imaquina033=True
    native.run=run
