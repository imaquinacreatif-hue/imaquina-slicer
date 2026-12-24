"""036: avisos dentro del programa y en el celular (Telegram o la página de avisos), para todas las impresoras.

El programa sigue sin abrir ninguna puerta a Internet: solo envía, y solo a los servicios que la persona conecta. Los secretos
se guardan protegidos por Windows y nunca se muestran ni se registran. Los avisos a la página van cifrados de extremo a extremo
(Web Push, RFC 8291): quien los transporta no puede leerlos."""
import base64
import io
import json
import os
import queue
import re
import secrets
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import deque
from pathlib import Path

PAGE = 'https://imaquina.ca/slicer/avisos/'
PUSH_HOSTS = re.compile(r'^(fcm\.googleapis\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.push\.services\.mozilla\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.notify\.windows\.com)$')
KINDS = dict(ia=True, fin=True, error=True, pausa=True, inicio=False, bobina=True)
RECENT = deque(maxlen=60); LOCK = threading.RLock(); QUEUE = queue.Queue(maxsize=100); CONFIG = None; B = None
b64 = lambda raw: base64.urlsafe_b64encode(raw).rstrip(b'=').decode()
un64 = lambda text: base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def protect(raw, back=False):
    from flashforge_cloud import crypt
    return crypt(raw, back)


class Config:
    """Preferencias en claro y, aparte, los secretos protegidos por Windows para este usuario."""

    def __init__(self, data, guard=protect):
        self.path = Path(data) / 'avisos.json'; self.vault = Path(data) / 'avisos.dpapi'; self.guard = guard
        self.kinds = dict(KINDS); self.secret = dict(bot=None, chat=None, name=None, vapid=None, phones=[])
        try:
            saved = json.loads(self.path.read_text(encoding='utf8')).get('kinds', {})
            self.kinds.update({k: bool(v) for k, v in saved.items() if k in KINDS})
        except (OSError, ValueError, AttributeError):
            pass
        try:
            self.secret.update(json.loads(guard(self.vault.read_bytes(), True)))
        except Exception:
            pass

    def save(self):
        for path, raw in ((self.path, json.dumps(dict(kinds=self.kinds)).encode()), (self.vault, self.guard(json.dumps(self.secret).encode()))):
            tmp = path.with_suffix(path.suffix + '.tmp'); tmp.write_bytes(raw); os.replace(tmp, path)

    def public(self):
        return dict(ok=True, kinds=dict(self.kinds), telegram=dict(bot=bool(self.secret['bot']), name=self.secret.get('name'), connected=bool(self.secret['chat'])),
                    phones=[dict(id=p['id'], name=p['name'], added=p['added']) for p in self.secret['phones']], page=PAGE)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, data=None, headers=None, method=None, timeout=20):
    """Única salida a Internet de este módulo. Los errores nunca incluyen la dirección (lleva secretos)."""
    opener = urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(urllib.request.Request(url, data=data, headers=headers or {}, method=method), timeout=timeout) as r:
            return r.status, r.read(200000)
    except urllib.error.HTTPError as e:
        return e.code, b''
    except OSError:
        raise ValueError('No hay conexión con el servicio de avisos') from None


# ---- Telegram
def telegram(token, method, fields=None, photo=None):
    if not re.fullmatch(r'\d{5,15}:[A-Za-z0-9_-]{30,64}', token or ''):
        raise ValueError('La clave del bot no es válida: cópiala completa desde BotFather')
    limit = uuid.uuid4().hex; body = b''
    for k, v in (fields or {}).items():
        body += ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (limit, k, v)).encode()
    if photo:
        body += ('--%s\r\nContent-Disposition: form-data; name="photo"; filename="camara.jpg"\r\nContent-Type: image/jpeg\r\n\r\n' % limit).encode() + photo + b'\r\n'
    body += ('--%s--\r\n' % limit).encode()
    # 039: sin datos que mandar, Telegram rechaza un formulario vacío (por eso no aceptaba ninguna clave): se pide sin cuerpo.
    url = 'https://api.telegram.org/bot%s/%s' % (token, method)
    status, raw = request(url, body, {'Content-Type': 'multipart/form-data; boundary=' + limit}, 'POST') if fields or photo else request(url)
    if status in (401, 404):
        raise ValueError('Telegram no reconoce esa clave: revisa que sea la de tu bot')
    if status != 200:
        raise ValueError('Telegram no aceptó el mensaje')
    return json.loads(raw).get('result')


# ---- Web Push (VAPID + aes128gcm)
def vapid_keys():
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    return b64(key.private_numbers().private_value.to_bytes(32, 'big'))


def _private(text):
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.derive_private_key(int.from_bytes(un64(text), 'big'), ec.SECP256R1())


def public_point(key):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)


def _hkdf(salt, key, info, size):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(hashes.SHA256(), size, salt, info).derive(key)


def encrypt(message, p256dh, auth, sender=None, salt=None):
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    sender = sender or ec.generate_private_key(ec.SECP256R1()); salt = salt or os.urandom(16); mine = public_point(sender)
    shared = sender.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p256dh))
    ikm = _hkdf(auth, shared, b'WebPush: info\0' + p256dh + mine, 32)
    key = _hkdf(salt, ikm, b'Content-Encoding: aes128gcm\0', 16); nonce = _hkdf(salt, ikm, b'Content-Encoding: nonce\0', 12)
    return salt + struct.pack('!IB', 4096, len(mine)) + mine + AESGCM(key).encrypt(nonce, message + b'\x02', None)


def vapid_header(private, endpoint, now=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    u = urllib.parse.urlsplit(endpoint); key = _private(private)
    claims = dict(aud='https://' + u.netloc, exp=int((now or time.time()) + 12 * 3600), sub='https://imaquina.ca')
    text = b64(b'{"typ":"JWT","alg":"ES256"}') + '.' + b64(json.dumps(claims).encode())
    r, s = decode_dss_signature(key.sign(text.encode(), ec.ECDSA(hashes.SHA256())))
    return 'vapid t=%s.%s, k=%s' % (text, b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big')), b64(public_point(key)))


def subscription(text):
    """El código que da la página del celular. Solo se aceptan los servicios de avisos de Google, Apple, Mozilla y Microsoft."""
    try:
        data = json.loads(un64(re.sub(r'\s', '', str(text))[:4000])); endpoint = data['e']; p = un64(data['p']); a = un64(data['a'])
        u = urllib.parse.urlsplit(endpoint)
        if u.scheme != 'https' or u.port not in (None, 443) or u.username or not PUSH_HOSTS.match(u.hostname or '') or len(endpoint) > 1500 or len(p) != 65 or p[0] != 4 or len(a) != 16:
            raise ValueError
        from cryptography.hazmat.primitives.asymmetric import ec
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p)
        return dict(endpoint=endpoint, p=data['p'], a=data['a'], name=str(data.get('n') or 'Celular')[:40])
    except Exception:
        raise ValueError('El código del celular no es válido: cópialo completo desde la página') from None


def push(phone, vapid, title, text):
    body = encrypt(json.dumps(dict(title=title, body=text), ensure_ascii=False).encode()[:3000], un64(phone['p']), un64(phone['a']))
    status, _ = request(phone['endpoint'], body, {'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream', 'TTL': '43200', 'Urgency': 'high', 'Authorization': vapid_header(vapid, phone['endpoint'])}, 'POST')
    return status


# ---- avisos
def emit(b, p, kind, text, photo=None, pause=False):
    """Apunta un aviso: se ve en el programa y, si está conectado y elegido, llega al celular."""
    if photo and isinstance(photo, str):
        photo = base64.b64decode(photo.split(',', 1)[-1])
    name = (p or {}).get('name') or (p or {}).get('model') or ''
    row = dict(id=uuid.uuid4().hex, at=int(time.time() * 1000), kind=kind, printer=(p or {}).get('id'), name=name, text=text, photo=photo, pause=pause)
    with LOCK:
        RECENT.append(row)
    if CONFIG and CONFIG.kinds.get(kind) and (CONFIG.secret['chat'] or CONFIG.secret['phones']):
        try:
            QUEUE.put_nowait(row)
        except queue.Full:
            pass
    return row


def recent(since):
    with LOCK:
        return dict(ok=True, now=int(time.time() * 1000), rows=[{**{k: v for k, v in r.items() if k != 'photo'}, 'hasPhoto': bool(r['photo'])} for r in RECENT if r['at'] > since])


def photo(uid):
    with LOCK:
        return next((r['photo'] for r in RECENT if r['id'] == uid and r['photo']), None)


def deliver(config, row, language='es'):
    import idiomas
    text = idiomas.translate(row['text'], language); title = row['name'] or 'Imaquina Slicer'; sent = 0; gone = []
    if config.secret['bot'] and config.secret['chat']:
        fields = dict(chat_id=config.secret['chat']); line = '%s\n%s' % (title, text)
        try:
            if row['photo']:
                telegram(config.secret['bot'], 'sendPhoto', dict(fields, caption=line[:1000]), row['photo'])
            else:
                telegram(config.secret['bot'], 'sendMessage', dict(fields, text=line[:3000]))
            sent += 1
        except ValueError:
            pass
    for phone in config.secret['phones']:
        try:
            status = push(phone, config.secret['vapid'], title, text)
            if status in (404, 410):
                gone.append(phone['id'])
            elif status in (200, 201, 202, 204):
                sent += 1
        except ValueError:
            pass
    if gone:
        config.secret['phones'] = [p for p in config.secret['phones'] if p['id'] not in gone]; config.save()
    return sent


class Watcher:
    """Convierte los cambios de estado de cada impresora en avisos. No repite y no avisa de lo que ya pasaba al arrancar."""

    def __init__(self):
        self.last = {}; self.incidents = None

    def status(self, pid, r):
        """(tipo, texto) o None."""
        if not r.get('ok'):
            return None      # un corte de comunicación no es un fallo de impresión
        now = r.get('status'); old = self.last.get(pid)
        if now in (None, 'unknown'):
            return None
        active = ('printing', 'paused', 'heating'); file = str(r.get('filename') or '').strip(); progress = r.get('progress')
        self.last[pid] = dict(status=now, file=file or (old or {}).get('file', ''), progress=progress if isinstance(progress, (int, float)) and now in active else (old or {}).get('progress'))
        if old is None or old['status'] == now:
            return None
        name = file or old.get('file') or ''; tail = ': ' + name if name else ''; was = old['status'] in active
        if now in ('error', 'failed') and old['status'] not in ('error', 'failed'):
            return 'error', 'La impresora se detuvo por un error' + tail
        if was and now == 'completed' or was and now == 'idle' and (old.get('progress') or 0) >= 98:
            return 'fin', 'Terminó la impresión' + tail
        if was and now in ('cancelled', 'idle'):
            return 'error', 'La impresión se detuvo antes de terminar' + tail
        if now == 'paused':
            return 'pausa', 'La impresión está en pausa' + tail
        if now == 'printing' and not was:
            return 'inicio', 'Empezó la impresión' + tail
        return None

    def tick(self, b):
        import vision
        fleet = b.printers()
        for p in fleet:
            found = self.status(p['id'], b.READINGS.get(p['id'], {}))
            if found and found[0] == 'pausa':
                import alerta_ia
                if alerta_ia.STORE and alerta_ia.STORE.paused(p['id']):
                    continue           # 040: ya se avisó de que la pausó la IA, y por qué
            if found:
                emit(b, p, found[0], found[1], snapshot(b, p) if found[0] != 'inicio' else None)
        alive = {pid: item for pid, item in list(vision.INCIDENTS.items()) if not item.simulated}
        if self.incidents is None:
            self.incidents = {i.id for i in alive.values()}
        for pid, item in alive.items():
            if item.id in self.incidents or item.status != 'alerting':
                continue
            self.incidents.add(item.id); p = next((p for p in fleet if p['id'] == pid), None); note = getattr(item, 'captureNote', None) or 'Posible fallo de impresión'
            if hasattr(item, 'votes'):
                import alerta_ia
                note = 'Posible fallo de: %s. %s' % alerta_ia.describe(item)[1:]
            emit(b, p, 'ia', note, getattr(item, 'capture', None), pause=True)


def snapshot(b, p):
    """La última imagen que ya tenga el Monitor. No abre una cámara nueva."""
    try:
        import camera
        with camera.LOCK:
            entry = camera.HUBS.get(p['id'])
        hub = entry and entry[1]
        return hub.frame if hub and hub.frame and time.time() - hub.updated < 60 else None
    except Exception:
        return None


def qr(text):
    import qrcode
    out = io.BytesIO(); qrcode.make(text, box_size=6, border=2).save(out); return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()


PAIR = {}


def action(b, payload):
    c = CONFIG; kind = payload.get('action')
    if kind == 'kinds':
        for k, v in (payload.get('kinds') or {}).items():
            if k in KINDS:
                c.kinds[k] = bool(v)
        c.save()
    elif kind == 'telegram':
        token = re.sub(r'\s+', '', str(payload.get('token') or '')); found = re.search(r'\d{5,15}:[A-Za-z0-9_-]{30,64}', token); token = found[0] if found else token; me = telegram(token, 'getMe'); code = secrets.token_hex(6)
        c.secret.update(bot=token, chat=None, name=me.get('username')); c.save(); PAIR.clear(); PAIR['code'] = code
        link = 'https://t.me/%s?start=%s' % (me['username'], code)
        return dict(c.public(), link=link, qr=qr(link))
    elif kind == 'telegram-check':
        if c.secret['bot'] and PAIR.get('code'):
            for row in telegram(c.secret['bot'], 'getUpdates', dict(timeout=0)) or []:
                message = row.get('message') or {}
                # Solo vale quien mande el código que muestra este programa: nadie más puede quedarse con los avisos.
                if message.get('text') == '/start ' + PAIR['code'] and (message.get('chat') or {}).get('type') == 'private':
                    c.secret['chat'] = str(message['chat']['id']); c.save(); PAIR.clear()
                    telegram(c.secret['bot'], 'sendMessage', dict(chat_id=c.secret['chat'], text='Imaquina Slicer ✔'))
                    break
    elif kind == 'telegram-off':
        c.secret.update(bot=None, chat=None, name=None); PAIR.clear(); c.save()
    elif kind == 'phone-link':
        if not c.secret['vapid']:
            c.secret['vapid'] = vapid_keys(); c.save()
        status, _ = request(PAGE, method='GET', timeout=10)
        if status != 200:
            raise ValueError('La página de avisos todavía no está publicada: de momento usa Telegram')
        link = PAGE + '#k=' + b64(public_point(_private(c.secret['vapid'])))
        return dict(c.public(), link=link, qr=qr(link))
    elif kind == 'phone-add':
        if not c.secret['vapid']:
            raise ValueError('Abre primero el código QR en el celular')
        s = subscription(payload.get('code')); s.update(id=uuid.uuid4().hex[:10], added=int(time.time() * 1000))
        c.secret['phones'] = ([p for p in c.secret['phones'] if p['endpoint'] != s['endpoint']] + [s])[-8:]; c.save()
    elif kind == 'phone-remove':
        c.secret['phones'] = [p for p in c.secret['phones'] if p['id'] != payload.get('id')]; c.save()
    elif kind == 'test':
        import idiomas
        sent = deliver(c, dict(name='Imaquina Slicer', text='Prueba de avisos: todo funciona', photo=None), idiomas.current(b.DATA))
        if not sent:
            raise ValueError('No se pudo enviar el aviso de prueba: revisa la conexión del celular')
        return dict(c.public(), sent=sent)
    else:
        raise ValueError('Solicitud no válida')
    return c.public()


def install(b, workers=True):
    global CONFIG, B
    CONFIG = Config(b.DATA); B = b
    if not workers:
        return

    def watch():
        w = Watcher()
        while True:
            try:
                w.tick(b)
            except Exception:
                pass
            time.sleep(3)

    def send():
        import idiomas
        while True:
            row = QUEUE.get()
            try:
                deliver(CONFIG, row, idiomas.current(b.DATA))
            except Exception:
                pass
    threading.Thread(target=watch, daemon=True, name='avisos').start()
    threading.Thread(target=send, daemon=True, name='avisos-envio').start()
