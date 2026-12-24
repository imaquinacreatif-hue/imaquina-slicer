"""Per-printer localhost relay: retain only printer-accepted slicer uploads.

No discovery impersonation, filesystem search, generated commands or retries.
The slicer must explicitly address this relay on the same Windows computer.
"""
import asyncio, email.policy, email.parser, hashlib, http.client, io, ipaddress
import json, threading, time, urllib.parse, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIMIT=__import__('gcode_limits').MAX_GCODE_BYTES
SERVERS = {}
LOCK = threading.RLock()
PATHS = {'/checkCode', '/detail', '/product', '/control', '/gcodeList',
         '/gcodeThumb', '/printGcode', '/getThum', '/uploadGcode', '/notifyWanBind'}
HOP = {'host', 'connection', 'transfer-encoding', 'keep-alive', 'upgrade',
       'proxy-authorization', 'proxy-authenticate', 'te', 'trailer'}


def enabled(p):
    return p.get('protocol') == 'flashforge' and p.get('flashStudioRelay', {}).get('enabled') is True


def folder(b, pid):
    result = b.DATA / 'flashstudio_uploads' / hashlib.sha256(pid.encode()).hexdigest()[:24]
    result.mkdir(parents=True, exist_ok=True)
    return result


def record(b, pid):
    return next((d for _, k, d in b.records() if k == 'slicer-transfer' and d.get('printer') == pid), {})


def update(b, pid, **values):
    with b.LOCK, b.connect() as c:
        d = record(b, pid)
        d.update(values, id='slicer-transfer-' + pid, printer=pid)
        b.write(c, 'slicer-transfer', d)
    b.notify()


def normalized(name):
    return urllib.parse.unquote(str(name)).replace('\\', '/').split('/')[-1].casefold()


def same_name(a, b):
    a, b = normalized(a), normalized(b)
    return a == b or (Path(a).stem == Path(b).stem and
                     Path(a).suffix in ('.3mf', '.gcode', '.gco', '.gc') and
                     Path(b).suffix in ('.3mf', '.gcode', '.gco', '.gc'))


def upload_file(content_type, body):
    if not content_type.lower().startswith('multipart/form-data;'):
        raise ValueError('El envío no contiene un archivo multipart compatible')
    message = email.parser.BytesParser(policy=email.policy.default).parsebytes(
        ('Content-Type: ' + content_type + '\r\nMIME-Version: 1.0\r\n\r\n').encode() + body)
    files = [p for p in message.iter_parts()
             if p.get_param('name', header='content-disposition') == 'gcodeFile']
    if len(files) != 1:
        raise ValueError('El envío debe contener un único gcodeFile')
    part = files[0]
    name = str(part.get_filename() or '').replace('\\', '/').split('/')[-1]
    data = part.get_payload(decode=True)
    if Path(name).suffix.lower() not in ('.3mf', '.gcode', '.gco', '.gc') or not data or len(data) > LIMIT:
        raise ValueError('Archivo enviado incompatible o mayor de 512 MB')
    return name, data


def accepted(status, data):
    try:
        value = json.loads(data)
        return 200 <= status < 300 and isinstance(value, dict) and type(value.get('code')) is int and value['code'] == 0
    except (ValueError, UnicodeError):
        return False


def capture(b, p, name, data, baseline_job, starts, *, received_via='flashstudio-relay', lan_session=None):
    sha = hashlib.sha256(data).hexdigest()
    target = folder(b, p['id']) / (sha + Path(name).suffix.lower())
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(data)
    temporary.replace(target)
    update(b, p['id'], receivedVia=received_via, lanSession=lan_session, upload=dict(name=name, sha256=sha, storedName=target.name,
           bytes=len(data), acceptedAt=time.time() * 1000, baselineJob=baseline_job,
           startAccepted=starts, startName=name if starts else None,
           boundJob=None), message='Archivo aceptado por la impresora; esperando el trabajo correspondiente', ok=True)
    stored = sorted((x for x in target.parent.iterdir() if x.suffix in ('.3mf', '.gcode', '.gco', '.gc')),
                    key=lambda x: x.stat().st_mtime)
    total = sum(x.stat().st_size for x in stored)
    while len(stored) > 32 or total > 500_000_000:
        old = stored.pop(0)
        if old == target:
            continue
        total -= old.stat().st_size
        old.unlink()


def observe_start(b, p, body, baseline_job):
    try:
        name = json.loads(body).get('fileName')
    except (ValueError, AttributeError):
        return
    with b.LOCK:
        d = record(b, p['id']); upload = dict(d.get('upload') or {})
        if upload and name and same_name(name, upload['name']):
            upload.update(startAccepted=True, startName=name, baselineJob=baseline_job,
                          startedAt=time.time() * 1000, boundJob=None)
            update(b, p['id'], upload=upload, message='Inicio aceptado; esperando identificación del trabajo')


def speed_evidence(b, p, data):
    # Evidence only. No fallback from stale positive values or G-code speeds.
    try:
        detail = json.loads(data).get('detail', {})
        fields = {k: detail[k] for k in ('currentPrintSpeed', 'printSpeedAdjust') if k in detail}
        if fields:
            update(b, p['id'], slicerSpeedEvidence=dict(receivedAt=time.time() * 1000,
                   fields=fields, source='Respuesta nativa /detail reenviada a Flash Studio'))
    except (ValueError, AttributeError):
        pass


class RelayHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def log_message(self, *args):
        pass

    def error(self, code, message):
        data = json.dumps({'code': -1, 'message': message}).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def forward(self):
        b, pid = self.server.bridge, self.server.printer_id
        p = b.printer(pid)
        if not p or not enabled(p):
            self.error(410, 'Receptor desactivado'); return
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.scheme or parsed.netloc or parsed.path not in PATHS or self.headers.get('Origin'):
            self.error(403, 'Solicitud no permitida'); return
        if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) > 1:
            self.error(400, 'Formato de envío no compatible'); return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 <= length <= LIMIT + 1_000_000:
                raise ValueError('Tamaño de envío no permitido')
            if self.command == 'POST' and length == 0:
                raise ValueError('Solicitud sin contenido')
            self.connection.settimeout(45)
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError('Envío incompleto')
            baseline = b.vision.current_job(b, pid)
            # Serialize transfer + start so a start cannot race ahead of capture.
            with self.server.transfer_lock:
                latest = b.printer(pid)
                if not latest or not enabled(latest) or any(latest.get(k) != p.get(k) for k in ('ip', 'port', 'serial', 'code')):
                    raise ValueError('La conexión cambió durante el envío')
                if parsed.path == '/uploadGcode':
                    old = dict(record(b, pid).get('upload') or {})
                    if old:
                        update(b, pid, priorUpload=old, upload={}, message='Recibiendo el siguiente envío; esperando aceptación')
                connection = http.client.HTTPConnection(p['ip'], int(p['port']), timeout=45)
                try:
                    headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
                    connection.request(self.command, self.path, body=body if length else None, headers=headers)
                    response = connection.getresponse()
                    data = response.read(6_000_001)
                    if len(data) > 6_000_000:
                        raise ValueError('Respuesta demasiado grande')
                    status, reason, response_headers = response.status, response.reason, response.getheaders()
                finally:
                    connection.close()
                if accepted(status, data):
                    if parsed.path == '/uploadGcode':
                        try:
                            name, payload = upload_file(self.headers.get('Content-Type', ''), body)
                            capture(b, p, name, payload, baseline, self.headers.get('printNow', '').lower() == 'true')
                        except (OSError, ValueError) as e:
                            update(b, pid, ok=False, message='La impresora aceptó el envío, pero no se pudo conservar: ' + str(e))
                    elif parsed.path == '/printGcode':
                        observe_start(b, p, body, baseline)
                    elif parsed.path == '/detail':
                        speed_evidence(b, p, data)
                elif parsed.path == '/uploadGcode':
                    update(b, pid, ok=False, message='La impresora no confirmó el archivo; no se vinculó al G-code')
            self.send_response(status, reason)
            for k, v in response_headers:
                if k.lower() not in HOP and k.lower() != 'content-length':
                    self.send_header(k, v)
            self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
        except (OSError, ValueError, http.client.HTTPException):
            # An uncertain upstream outcome must never be retried automatically.
            update(b, pid, ok=False, message='No se confirmó el resultado del envío. Consulta la impresora antes de reenviarlo.')
            try:
                self.error(502, 'No se confirmó la respuesta de la impresora; el receptor no repite órdenes')
            except OSError:
                pass


def configure(b, p, active):
    if not isinstance(active, bool) or p.get('protocol') != 'flashforge':
        raise ValueError('Selecciona una FlashForge con conexión HTTP compatible')
    p = dict(p)
    settings = dict(p.get('flashStudioRelay') or {})
    if active and not settings.get('address'):
        used = {x.get('flashStudioRelay', {}).get('address') for x in b.printers()}
        index = int(hashlib.sha256(p['id'].encode()).hexdigest()[:8], 16) % 65534 + 1
        for offset in range(65534):
            candidate = (index + offset) % 65534 + 1
            address = '127.77.%d.%d' % divmod(candidate, 256)
            if address not in used:
                settings['address'] = address; break
    settings['enabled'] = active
    p['flashStudioRelay'] = settings
    # Bind before persisting enabled, so port conflicts cannot look successful.
    if active:
        try:
            ensure(b, p)
        except OSError:
            raise ValueError('No se pudo abrir el receptor local en el puerto 8898; no se activó la recepción') from None
    else:
        stop(p['id'])
    with b.LOCK, b.connect() as c:
        b.write(c, 'printer', p)
    b.notify()
    return status(b, p)


def ensure(b, p):
    address = p.get('flashStudioRelay', {}).get('address', '')
    if not ipaddress.ip_address(address).is_loopback:
        raise ValueError('El receptor debe usar una dirección local')
    with LOCK:
        if p['id'] in SERVERS:
            return
        server = ThreadingHTTPServer((address, 8898), RelayHandler)
        server.daemon_threads = True
        server.bridge, server.printer_id, server.transfer_lock = b, p['id'], threading.RLock()
        SERVERS[p['id']] = server
        threading.Thread(target=server.serve_forever, daemon=True).start()


def stop(pid):
    with LOCK:
        server = SERVERS.pop(pid, None)
    if server:
        server.shutdown(); server.server_close()


def status(b, p):
    d = record(b, p['id'])
    return dict(enabled=enabled(p), listening=p['id'] in SERVERS,
                address=p.get('flashStudioRelay', {}).get('address'), port=8898,
                message=d.get('message'), upload=d.get('upload'),
                slicerSpeedEvidence=d.get('slicerSpeedEvidence'))


def match(b, p, r, job, *, lan_session=None):
    d = record(b, p['id']); upload = d.get('upload') or {}
    # Check provenance in the same record snapshot as the payload, including
    # when a concurrent passive upload replaced a previously relayed one.
    if d.get('receivedVia') == 'passive-lan' and (not lan_session or d.get('lanSession') != lan_session):
        raise ValueError('Esta copia requiere la verificación de su sesión LAN original')
    if not upload or not upload.get('startAccepted'):
        raise ValueError('Receptor activo: esperando un envío e inicio aceptados desde Flash Studio')
    if upload.get('baselineJob') == job:
        raise ValueError('El archivo recibido corresponde a un envío posterior; esperando el nuevo trabajo')
    if upload.get('boundJob') not in (None, job):
        raise ValueError('Este archivo ya se vinculó a otro trabajo; esperando el siguiente envío')
    if upload.get('boundJob') is None and time.time() * 1000 - upload.get('startedAt', upload['acceptedAt']) > 900_000:
        raise ValueError('El inicio recibido ya caducó; esperando un nuevo envío confirmado')
    if not same_name(upload.get('startName'), r.get('filename')):
        raise ValueError('El nombre del trabajo no coincide con el envío confirmado')
    path = folder(b, p['id']) / upload['storedName']
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != upload['sha256']:
        raise ValueError('La copia del envío no conserva su integridad')
    if path.suffix == '.3mf':
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members = [i for i in z.infolist() if i.filename.lower().endswith(('.gcode', '.gco', '.gc'))]
            if len(members) != 1 or members[0].file_size > LIMIT:
                raise ValueError('El envío debe contener una única placa laminada de hasta 512 MB')
            data = z.read(members[0])
    text = data.decode('utf-8-sig')
    b.valid_gcode(text, LIMIT)
    if r.get('layers'):
        import layer_identity
        counts = layer_identity.counts(text)
        if counts['actual'] and not layer_identity.matches(counts['actual'], r['layers'], counts):
            raise ValueError('Las capas del archivo recibido no coinciden con el trabajo')
    return Path(upload['name']).stem + '.gcode', text, upload['sha256']


def bound(b, pid, job, sha):
    with b.LOCK:
        d = record(b, pid); upload = dict(d.get('upload') or {})
        if upload.get('sha256') == sha:
            upload['boundJob'] = job
            update(b, pid, upload=upload, message='G-code cargado del envío exacto aceptado por la impresora')


def acquire(b, p, job, filename):
    with LOCK:
        server = SERVERS.get(p['id'])
    if not server:
        raise ValueError('El receptor de Flash Studio todavía no está escuchando')
    with server.transfer_lock:
        r = dict(b.READINGS.get(p['id'], {}))
        name, text, sha = match(b, p, r, job)
        if (b.vision.current_job(b, p['id']) != job or not r.get('ok') or
                r.get('filename') != filename or time.time() * 1000 - r.get('timestamp', 0) >= 15_000):
            raise ValueError('El trabajo cambió o su lectura caducó; no se vinculó el envío')
        b.save_gcode(p['id'], name, text, expected_job=job)
        bound(b, p['id'], job, sha)


async def worker(b):
    while True:
        fleet = {p['id']: p for p in b.printers()}
        for pid in list(SERVERS):
            if pid not in fleet or not enabled(fleet[pid]):
                await asyncio.to_thread(stop, pid)
        for p in fleet.values():
            if enabled(p) and p['id'] not in SERVERS:
                try:
                    await asyncio.to_thread(ensure, b, p)
                except (OSError, ValueError):
                    update(b, p['id'], ok=False, message='No se pudo abrir el receptor local; revisa el puerto 8898')
        await asyncio.sleep(3)
