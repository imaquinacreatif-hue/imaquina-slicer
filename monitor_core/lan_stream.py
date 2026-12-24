"""Receive-only TCP/HTTP reconstruction. No sockets or printer commands here.

Uploads require a captured SYN, complete request, matching response and code0.
Incomplete/rejected transfers never produce an accepted-file event.
"""
import collections, gzip, hashlib, io, json, time, uuid
import lan_protocol as protocol

LIMIT = __import__('gcode_limits').MAX_CAPTURE_BYTES


class Stream:
    def __init__(self, origin):
        self.origin = origin
        self.data = bytearray()
        self.base = self.cursor = 0
        self.pending = []

    def push(self, seq, data):
        offset = ((seq-self.origin+(1 << 31)) % (1 << 32))-(1 << 31)
        if offset < 0:
            raise ValueError('Secuencia anterior al inicio TCP')
        self.pending.append((offset, data))
        self.pending.sort(key=lambda x: x[0])
        while self.pending:
            start, payload = self.pending[0]
            end = self.base + len(self.data)
            if start > end:
                break
            self.pending.pop(0)
            left = max(start, self.base)
            right = min(start+len(payload), end)
            if left < right and self.data[left-self.base:right-self.base] != payload[left-start:right-start]:
                raise ValueError('Segmentos TCP contradictorios')
            if start+len(payload) > end:
                self.data.extend(payload[end-start:])
        if len(self.data)+sum(len(x[1]) for x in self.pending) > LIMIT:
            raise ValueError('Flujo TCP excede 110 MB')

    def take(self):
        start = self.cursor-self.base
        end = self.data.find(b'\r\n\r\n', start)
        if end < 0:
            if len(self.data)-start > 64_000:
                raise ValueError('Cabecera HTTP demasiado grande')
            return None
        # Determine one complete message without rejecting a later partial one.
        header = bytes(self.data[start:end+4])
        lines = header[:-4].split(b'\r\n')
        headers = {}
        for line in lines[1:]:
            key, sep, value = line.partition(b':')
            if not sep or key.lower() in headers:
                raise ValueError('Cabecera HTTP inválida o repetida')
            headers[key.lower()] = value.strip()
        size = end+4-start
        if b'transfer-encoding' in headers:
            if headers[b'transfer-encoding'].lower() != b'chunked' or b'content-length' in headers:
                raise ValueError('Encuadre HTTP ambiguo')
            try:
                _, stop = protocol.chunked(self.data, end+4)
            except ValueError as error:
                if 'incompleto' in str(error):
                    return None
                raise
            size = stop-start
        else:
            length = int(headers.get(b'content-length', b'0'))
            if not 0 <= length <= LIMIT:
                raise ValueError('Tamaño HTTP no válido')
            size += length
            if len(self.data)-start < size:
                return None
        result = protocol.messages(bytes(self.data[start:start+size]))[0]
        self.cursor += size
        # Retain 64 KB of history for retransmissions, not whole completed files.
        cut = max(0, self.cursor-self.base-65536)
        if cut:
            del self.data[:cut]
            self.base += cut
        return result


class Engine:
    def __init__(self, emit):
        self.emit = emit
        self.flows = {}
        self.stats = collections.Counter()

    def fail(self, key, reason):
        flow = self.flows.pop(key, None)
        self.stats['discardedConnections'] += 1
        if flow and flow.get('uploadSeen'):
            self.emit(dict(kind='incomplete', printer=flow['target']['id'],
                           transfer=flow['id'], message=reason, timestamp=time.time()*1000))

    def feed(self, item, targets, now=None):
        now = time.time() if now is None else now
        if not item:
            return
        (source, sport, target, dport), seq, flags, payload = item
        targets = {(p['ip'], int(p.get('port', 8898))): p for p in targets}
        if (target, dport) in targets:
            key, direction, printer = (source, sport, target, dport), 0, targets[(target, dport)]
        elif (source, sport) in targets:
            key, direction, printer = (target, dport, source, sport), 1, targets[(source, sport)]
        else:
            return
        self.stats['packets'] += 1
        self.stats['responses' if direction else 'requests'] += 1
        if not direction and flags & 2 and not flags & 16:
            previous = self.flows.get(key)
            if not previous or previous['origin'] != seq:
                if previous:
                    self.fail(key, 'Conexión reemplazada antes de completar el envío')
                if len(self.flows) >= 64:
                    self.fail(min(self.flows, key=lambda k:self.flows[k]['last']), 'Límite de conexiones')
                self.flows[key] = dict(id=uuid.uuid4().hex, origin=seq, target=dict(printer),
                    streams=[Stream(seq), None], requests=collections.deque(), last=now,
                    uploadSeen=False, started=now*1000)
        flow = self.flows.get(key)
        if not flow:
            return # Never infer an upload from a connection whose beginning was missed.
        if flow['target']['id'] != printer['id']:
            self.fail(key, 'Cambió la identidad de la impresora durante el envío')
            return
        flow['last'] = now
        try:
            if direction and flags & 2:
                if flow['streams'][1] is None:
                    flow['streams'][1] = Stream(seq)
                elif flow['streams'][1].origin != seq:
                    raise ValueError('Inicio de respuesta TCP contradictorio')
            stream = flow['streams'][direction]
            if payload:
                if stream is None:
                    raise ValueError('Falta el inicio TCP de la respuesta')
                stream.push(seq, payload)
                while True:
                    # Announce an upload as soon as its headers arrive, before
                    # a large body finishes and the printer starts the new job.
                    if not direction:
                        offset = stream.cursor-stream.base
                        end = stream.data.find(b'\r\n\r\n',offset)
                        if end >= 0 and flow.get('announcedCursor') != stream.cursor:
                            first = bytes(stream.data[offset:end]).split(b'\r\n',1)[0]
                            flow['requestBaseline'] = printer.get('baselineJob')
                            if first.startswith(b'POST /uploadGcode HTTP/1.'):
                                flow['id'] = uuid.uuid4().hex
                                flow['uploadSeen'] = True
                                self.emit(dict(kind='begin',printer=printer['id'],transfer=flow['id'],
                                    baselineJob=flow['requestBaseline'],timestamp=now*1000))
                            flow['announcedCursor'] = stream.cursor
                    message = stream.take()
                    if message is None:
                        break
                    if not direction:
                        path = message['first'].split()[1].split('?', 1)[0]
                        message['path'] = path
                        message['transfer'] = flow['id']
                        message['baselineJob'] = flow.get('requestBaseline')
                        if len(flow['requests']) >= 16:
                            raise ValueError('Demasiadas solicitudes HTTP pendientes')
                        flow['requests'].append(message)
                    else:
                        code = int(message['first'].split()[1])
                        if 100 <= code < 200:
                            continue
                        if not flow['requests']:
                            raise ValueError('Respuesta sin solicitud completa')
                        request = flow['requests'].popleft()
                        self.pair(flow, request, message, now)
                        if request['path'] == '/uploadGcode':
                            flow['uploadSeen'] = False
            # FIN can arrive before a retransmitted missing segment; keep incomplete
            # streams until their deadline, allowing reordering of the final packets.
            if flags & 4:
                self.fail(key, 'Conexión interrumpida')
        except (ValueError, UnicodeError, TypeError, KeyError, IndexError, OSError):
            self.fail(key, 'Envío incompleto o protocolo no verificable; no se vinculó')
        self.expire(now)

    def expire(self, now=None):
        now = time.time() if now is None else now
        for key, flow in list(self.flows.items()):
            if now-flow['last'] > 90:
                self.fail(key, 'La recepción TCP caducó antes de completarse')
        while sum(sum(len(s.data)+sum(len(x[1]) for x in s.pending)
                      for s in f['streams'] if s) + sum(len(r['body']) for r in f['requests'])
                  for f in self.flows.values()) > 220_000_000:
            self.fail(min(self.flows, key=lambda k:self.flows[k]['last']), 'Límite de memoria de recepción')

    def pair(self, flow, request, response, now):
        body = response['body']
        encoding = response['headers'].get('content-encoding', 'identity').lower()
        if encoding == 'gzip':
            with gzip.GzipFile(fileobj=io.BytesIO(body)) as gz:
                body = gz.read(6_000_001)
        elif encoding != 'identity':
            raise ValueError('Compresión HTTP no compatible')
        if len(body) > 6_000_000:
            raise ValueError('Respuesta demasiado grande')
        try:
            value = json.loads(body)
        except (ValueError, UnicodeError):
            value = {}
        ok = (200 <= int(response['first'].split()[1]) < 300 and isinstance(value, dict)
              and type(value.get('code')) is int and value['code'] == 0)
        base = dict(printer=flow['target']['id'], transfer=request['transfer'], timestamp=now*1000,
                    baselineJob=request.get('baselineJob'))
        path = request['path']
        self.stats[path] += 1
        if path == '/uploadGcode':
            if not ok:
                self.emit(dict(base, kind='rejected', message='La impresora no aceptó el archivo'))
                return
            name, payload = protocol.multipart(request['headers'].get('content-type', ''), request['body'])
            declared = request['headers'].get('filesize')
            if declared is not None and int(declared) != len(payload):
                raise ValueError('fileSize no coincide con el archivo transmitido')
            self.emit(dict(base, kind='upload', name=name, data=payload,
                sha256=hashlib.sha256(payload).hexdigest(),
                starts=request['headers'].get('printnow', '').lower() == 'true'))
        elif path == '/printGcode' and ok:
            start = json.loads(request['body'])
            if isinstance(start, dict) and isinstance(start.get('fileName'), str):
                self.emit(dict(base, kind='start', name=start['fileName']))
        elif path == '/detail' and ok and isinstance(value.get('detail'), dict):
            fields = {k:v for k,v in value['detail'].items() if k in
                      ('currentPrintSpeed', 'printSpeedAdjust', 'printFileName', 'status')}
            self.emit(dict(base, kind='speed', fields=fields))
