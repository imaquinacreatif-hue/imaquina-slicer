"""Offline PCAPNG diagnostics; never sends traffic or modifies Imaquina Print.

Accept complete HTTP uploads only when their paired native reply confirms code0.
Do not export authentication headers or complete JSON request/response bodies.
"""
import argparse, collections, email.parser, email.policy, gzip, hashlib, io, ipaddress
import json, math, re, struct, zipfile
from pathlib import Path

LIMIT = __import__('gcode_limits').MAX_CAPTURE_BYTES


def packets(path):
    endian = '<'; interfaces = []; section = False
    with Path(path).open('rb') as stream:
        while True:
            header = stream.read(12)
            if not header:
                return
            if len(header) != 12:
                raise ValueError('Bloque PCAPNG incompleto')
            if header[:4] == b'\x0a\x0d\x0d\x0a':
                if header[8:12] == b'\x4d\x3c\x2b\x1a': endian = '<'
                elif header[8:12] == b'\x1a\x2b\x3c\x4d': endian = '>'
                else: raise ValueError('Orden de bytes PCAPNG no reconocido')
                interfaces = []; section = True
            elif not section:
                raise ValueError('Falta cabecera PCAPNG')
            kind, size = struct.unpack(endian+'II', header[:8])
            if not 12 <= size <= 20_000_000 or size % 4:
                raise ValueError('Tamaño PCAPNG no válido')
            rest = stream.read(size - 12)
            block = header + rest
            if len(block) != size or struct.unpack(endian+'I', block[-4:])[0] != size:
                raise ValueError('Bloque PCAPNG truncado o inconsistente')
            body = block[8:-4]
            if kind == 1:
                if len(body) < 8: raise ValueError('Interfaz PCAPNG incompleta')
                link = struct.unpack(endian+'H', body[:2])[0]; resolution = 1e-6; offset = 0
                pos = 8
                while pos + 4 <= len(body):
                    code, length = struct.unpack_from(endian+'HH', body, pos); pos += 4
                    value = body[pos:pos+length]; pos += (length + 3) & ~3
                    if len(value) != length: raise ValueError('Opción PCAPNG truncada')
                    if code == 0: break
                    if code == 9 and length == 1:
                        exponent = value[0]; resolution = (2 if exponent & 128 else 10) ** -(exponent & 127)
                    if code == 14 and length == 8: offset = struct.unpack(endian+'q', value)[0]
                interfaces.append((link, resolution, offset))
            elif kind == 6:
                if len(body) < 20: raise ValueError('Paquete PCAPNG incompleto')
                index, hi, lo, captured, original = struct.unpack_from(endian+'IIIII', body)
                if index >= len(interfaces) or captured > original or captured > len(body)-20:
                    raise ValueError('Paquete PCAPNG no válido')
                link, resolution, offset = interfaces[index]
                if captured != original:
                    # Missing packet bytes cannot be manufactured.
                    raise ValueError('La captura recortó paquetes; se necesita pkt-size0')
                yield link, body[20:20+captured], ((hi << 32) | lo)*resolution + offset


def tcp(link, frame, allow_host_offload=False):
    wifi = False
    def wifi_ipv4(frame):
        if len(frame) < 32: return
        fc = struct.unpack_from('<H', frame)[0]
        if ((fc >> 2) & 3) != 2 or ((fc >> 4) & 15) not in (0, 8) or fc & 0x4000: return
        header = 24 + (6 if fc & 0x300 == 0x300 else 0) + (2 if fc & 0x80 else 0) + (4 if fc & 0x8000 and fc & 0x80 else 0)
        if frame[header:header+8] != b'\xaa\xaa\x03\0\0\0\x08\0': return
        return frame[header+8:]
    if link == 1:
        if len(frame) < 14: return
        ethertype = struct.unpack_from('!H', frame, 12)[0]; pos = 14
        while ethertype in (0x8100, 0x88a8):
            if len(frame) < pos+4: return
            ethertype = struct.unpack_from('!H', frame, pos+2)[0]; pos += 4
        if ethertype == 0x800: data = frame[pos:]
        else:
            data = wifi_ipv4(frame)
            if data is None: return
            wifi = True
    elif link == 105:
        data = wifi_ipv4(frame)
        if data is None: return
        wifi = True
    elif link in (101, 228): data = frame
    else: return
    if len(data) < 20 or data[0] >> 4 != 4 or data[9] != 6: return
    ihl = (data[0] & 15)*4; total = struct.unpack_from('!H', data, 2)[0]
    if total == 0 and (wifi or allow_host_offload): total = len(data) # Host snapshot before LSO segmentation
    if ihl < 20 or total > len(data) or total < ihl+20: return
    if struct.unpack_from('!H', data, 6)[0] & 0x3fff:
        raise ValueError('Fragmentación IPv4 todavía no soportada por este analizador')
    source, target = str(ipaddress.ip_address(data[12:16])), str(ipaddress.ip_address(data[16:20]))
    sport, dport, seq = struct.unpack_from('!HHI', data, ihl)
    length = (data[ihl+12] >> 4)*4; flags = data[ihl+13]
    if length < 20 or ihl+length > total: return
    return (source, sport, target, dport), seq + (1 if flags & 2 else 0), flags, data[ihl+length:total]


def assemble(segments):
    if not segments: return b'', []
    reference = segments[0][0]
    ordered = sorted((((seq-reference+(1 << 31)) % (1 << 32))-(1 << 31), payload, stamp)
                     for seq, payload, stamp in segments)
    origin = ordered[0][0]; result = bytearray(); stamps = []
    for start, payload, stamp in ordered:
        start -= origin
        if start > len(result):
            raise ValueError('Faltan segmentos TCP; no se reconstruyó el flujo')
        overlap = min(len(payload), len(result)-start)
        if result[start:start+overlap] != payload[:overlap]:
            raise ValueError('Retransmisiones TCP con bytes contradictorios')
        if overlap < len(payload):
            result.extend(payload[overlap:]); stamps.append((start, start+len(payload), stamp))
        if len(result) > LIMIT:
            raise ValueError('Flujo TCP mayor del límite de diagnóstico')
    return bytes(result), stamps


def chunked(data, pos):
    body = bytearray()
    while True:
        end = data.find(b'\r\n', pos)
        if end < 0: raise ValueError('Chunk HTTP incompleto')
        try: length = int(data[pos:end].split(b';', 1)[0], 16)
        except ValueError: raise ValueError('Chunk HTTP inválido')
        if not 0 <= length <= LIMIT-len(body): raise ValueError('Chunk HTTP demasiado grande')
        pos = end+2
        if length == 0:
            while True:
                end = data.find(b'\r\n', pos)
                if end < 0: raise ValueError('Final HTTP incompleto')
                if end == pos: return bytes(body), end+2
                pos = end+2
        if len(data) < pos+length+2 or data[pos+length:pos+length+2] != b'\r\n':
            raise ValueError('Cuerpo HTTP incompleto')
        body.extend(data[pos:pos+length]); pos += length+2


def messages(data, stamps=()):
    result = []; pos = 0
    while pos < len(data):
        start = pos; end = data.find(b'\r\n\r\n', pos)
        if end < 0: raise ValueError('Cabecera HTTP incompleta')
        if end-pos > 64_000: raise ValueError('Cabecera HTTP demasiado grande')
        lines = data[pos:end].split(b'\r\n'); first = lines[0].decode('ascii')
        if not re.fullmatch(r'(?:[A-Z]+ /\S* HTTP/1\.[01]|HTTP/1\.[01] \d{3}(?: .*)?)', first):
            raise ValueError('El flujo no comienza con HTTP reconocido')
        headers = {}
        for line in lines[1:]:
            key, separator, value = line.partition(b':')
            if not separator: raise ValueError('Cabecera HTTP inválida')
            key = key.decode('ascii').lower()
            if key in headers: raise ValueError('Cabecera HTTP repetida; no se asume su significado')
            headers[key] = value.strip().decode('latin1')
        pos = end+4
        if 'transfer-encoding' in headers:
            if headers['transfer-encoding'].lower() != 'chunked' or 'content-length' in headers:
                raise ValueError('Encuadre HTTP ambiguo o no soportado')
            body, pos = chunked(data, pos)
        else:
            response = first.startswith('HTTP/')
            code = int(first.split()[1]) if response else None
            if 'content-length' not in headers and response and not (100 <= code < 200 or code in (204, 304)):
                raise ValueError('Respuesta sin Content-Length todavía no soportada')
            length = int(headers.get('content-length', '0'))
            if not 0 <= length <= LIMIT or pos+length > len(data): raise ValueError('Cuerpo HTTP incompleto')
            body = data[pos:pos+length]; pos += length
        received = max((stamp for left, right, stamp in stamps if left < pos and right > start), default=None)
        result.append(dict(first=first, headers=headers, body=body, timestamp=received))
    return result


def multipart(content_type, body):
    message = email.parser.BytesParser(policy=email.policy.default).parsebytes(
        ('Content-Type: '+content_type+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+body)
    if not message.is_multipart(): raise ValueError('No es multipart')
    parts = [p for p in message.iter_parts() if p.get_param('name', header='content-disposition') == 'gcodeFile']
    if len(parts) != 1: raise ValueError('No hay un gcodeFile único')
    name = str(parts[0].get_filename() or '').replace('\\', '/').split('/')[-1]
    payload = parts[0].get_payload(decode=True)
    if not payload or Path(name).suffix.lower() not in ('.3mf', '.gcode', '.gco', '.gc'):
        raise ValueError('El archivo transmitido no tiene un formato compatible')
    return name, payload


def analyze(paths, printer_ips, destination=None):
    ips = set(printer_ips); flows = collections.defaultdict(lambda: [[], []]); generations = {}; syns = {}; errors = []
    count = 0; starts = set()
    for path in paths:
        for link, frame, stamp in packets(path):
            item = tcp(link, frame)
            if not item: continue
            key, seq, flags, payload = item
            source, sport, target, dport = key
            if target in ips and dport == 8898: canonical, direction = key, 0
            elif source in ips and sport == 8898: canonical, direction = (target, dport, source, sport), 1
            else: continue
            if not direction and flags & 2 and not flags & 16 and syns.get(canonical) != seq:
                generations[canonical] = generations.get(canonical, -1)+1; syns[canonical] = seq
                starts.add((canonical, generations[canonical]))
            generation = generations.get(canonical, 0); flow = flows[(canonical, generation)]
            if payload:
                count += 1; flow[direction].append((seq % (1 << 32), payload, stamp))
    uploads = []; speeds = []; requests_seen = collections.Counter()
    for (key, generation), directions in flows.items():
        try:
            request_data, request_stamps = assemble(directions[0]); response_data, response_stamps = assemble(directions[1])
            requests = messages(request_data, request_stamps); responses = messages(response_data, response_stamps)
            responses = [r for r in responses if not 100 <= int(r['first'].split()[1]) < 200]
            if len(requests) != len(responses): raise ValueError('Solicitudes y respuestas incompletas; no se emparejaron')
            for request, response in zip(requests, responses):
                path = request['first'].split()[1].split('?', 1)[0]; requests_seen[path] += 1
                body = response['body']
                encoding = response['headers'].get('content-encoding', 'identity').lower()
                if encoding == 'gzip':
                    with gzip.GzipFile(fileobj=io.BytesIO(body)) as decoded: body = decoded.read(LIMIT+1)
                    if len(body) > LIMIT: raise ValueError('Respuesta comprimida demasiado grande')
                elif encoding != 'identity': raise ValueError('Codificación HTTP no soportada: '+encoding)
                try: value = json.loads(body)
                except (ValueError, UnicodeError): value = {}
                success = 200 <= int(response['first'].split()[1]) < 300 and isinstance(value, dict) and type(value.get('code')) is int and value['code'] == 0
                if path == '/uploadGcode':
                    name, payload = multipart(request['headers'].get('content-type', ''), request['body'])
                    sha = hashlib.sha256(payload).hexdigest()
                    confirmed = success if (key, generation) in starts else None
                    evidence = dict(printerIP=key[2], name=name, bytes=len(payload), sha256=sha,
                                    nativeResponseCode0=success, printerAccepted=confirmed, timestamp=response['timestamp'])
                    if confirmed and destination:
                        destination = Path(destination); destination.mkdir(parents=True, exist_ok=True)
                        target = destination/(sha+Path(name).suffix.lower()); target.write_bytes(payload)
                        evidence['storedFile'] = target.name
                    uploads.append(evidence)
                if path == '/detail' and success:
                    detail = value.get('detail', {})
                    if isinstance(detail, dict):
                        fields = {}
                        for name in ('currentPrintSpeed', 'printSpeedAdjust', 'printLayer', 'printProgress', 'printDuration'):
                            number = detail.get(name)
                            if type(number) in (int, float) and math.isfinite(number): fields[name] = number
                        if fields: speeds.append(dict(printerIP=key[2], timestamp=response['timestamp'], fields=fields))
        except (ValueError, UnicodeError, TypeError, OSError) as error:
            errors.append(dict(printerIP=key[2], connection=generation, issue=str(error)))
    speeds.sort(key=lambda item: item['timestamp'] if item['timestamp'] is not None else -1)
    return dict(version='diagnostic1.0', packets=count, connections=len(flows), requests=dict(requests_seen),
                uploads=uploads, speedReadings=speeds, issues=errors,
                credentialsExported=False, monitorModified=False, automaticBindingImplemented=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', nargs='+'); parser.add_argument('--printer', action='append', required=True)
    parser.add_argument('--out', required=True); options = parser.parse_args()
    destination = Path(options.out); destination.mkdir(parents=True, exist_ok=True)
    report = analyze(options.captures, options.printer, destination)
    (destination/'resultado.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Análisis guardado; archivos aceptados:', sum(v['printerAccepted'] is True for v in report['uploads']),
          '; lecturas de velocidad:', len(report['speedReadings']), '; flujos con incidencias:', len(report['issues']))
