"""Desktop integration of passive reception and printer-accepted G-code binding."""
import asyncio, hashlib, json, os, shutil, subprocess, sys, threading, time, uuid
from pathlib import Path
import flashstudio_relay as relay
import lan_capture_helper as helper
import live_speed
import lan_files

LOCK = threading.RLock()
STATE = dict(state='not-started')
ATTEMPTED = False
CLOSING = False
PROCESSED = set()
CLEANUP = set()


def enabled(b):
    return next((d.get('enabled', True) for _, k, d in b.records()
                 if k == 'lan-settings' and d.get('id') == 'lan-reception'), True)


def applies(b, p):
    return enabled(b) and p.get('protocol') == 'flashforge' and int(p.get('port',8898)) == 8898


def folder():
    session = STATE.get('session')
    return helper.root()/session if session else None


def write_config(b, active=True):
    path = folder()
    if not path:
        return
    fleet = [dict(id=p['id'], ip=p.get('ip'), port=p.get('port',8898),cameraEnabled=p.get('cameraEnabled',True),serial=p.get('serial',''),
                  baselineJob=b.vision.current_job(b,p['id'])) for p in b.printers()
             if applies(b,p)]
    helper.atomic(path/'config.json', dict(enabled=active and not CLOSING, heartbeat=time.time(), printers=fleet))


def launch(b):
    global ATTEMPTED
    ATTEMPTED = True
    if os.name != 'nt':
        STATE.update(state='unsupported', message='La recepción LAN continua requiere Windows.')
        return
    session = uuid.uuid4().hex
    path = helper.root()/session
    path.mkdir(parents=True)
    STATE.clear(); STATE.update(state='starting', session=session, startedAt=time.time()*1000)
    write_config(b)
    # The elevated process is this installed, frozen application, not a downloaded
    # script. No shell parsing of printer names, credentials or arbitrary paths.
    import ctypes
    args = ['--lan-capture-helper',session]
    if not getattr(sys, 'frozen', False):
        args.insert(0,str(Path(__file__).with_name('desktop.py')))
    shell = ctypes.windll.shell32.ShellExecuteW
    shell.argtypes = [ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_wchar_p,
                      ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_int]
    shell.restype = ctypes.c_void_p
    code = shell(None,'runas',sys.executable,subprocess.list2cmdline(args),None,0)
    if not code or code <= 32:
        STATE.update(state='permission-denied', message='Windows no autorizó la recepción LAN. Pulsa Reintentar y acepta el permiso en esta PC.')
    b.notify()


def status(b):
    result = dict(STATE)
    result.update(enabled=enabled(b), scope='FlashForge HTTP 8898 registradas y futuras',
                  transport='receive-only-ip', helperRequiresWindowsPermission=True)
    path = folder()
    status_file = path/('failure.json' if (path/'failure.json').is_file() else 'status.json') if path else None
    if status_file and status_file.is_file() and result.get('state') != 'permission-denied':
        try:
            sample = lan_files.read_json(status_file)
            sample = {k:v for k,v in sample.items() if k in ('state','timestamp','message',
                'interfaces','printers','packets','stats','errorType','phase','winerror','errno')}
            stale = time.time()*1000-sample.get('timestamp',0) > 5000
            result.update(sample,lastHelperStatus=dict(sample),helperStale=stale)
            if stale and sample.get('state') not in ('error','stopped'):
                result.update(state='expired', message='La recepción LAN dejó de responder. Pulsa Reintentar.')
        except (ValueError,OSError):
            pass
    elif result.get('state') == 'starting' and time.time()*1000-result.get('startedAt',0) > 30000:
        result.update(state='waiting-permission', message='Esperando autorización o arranque de Windows. La captura todavía no está confirmada.')
    if not result['enabled']:
        result['state'] = 'disabled'
    return result


def configure(b, active):
    global ATTEMPTED
    if type(active) is not bool:
        raise ValueError('Selecciona activar o desactivar recepción LAN')
    with b.LOCK,b.connect() as conn:
        b.write(conn,'lan-settings',dict(id='lan-reception',enabled=active))
    write_config(b,False)
    ATTEMPTED = False
    STATE.clear(); STATE.update(state='not-started' if active else 'disabled')
    if active:
        launch(b)
    b.notify()
    return status(b)


def consume(b, event, path=None):
    """One ordered helper event. Also used for replaying real capture fixtures."""
    p = b.printer(event.get('printer'))
    if not p or not applies(b,p):
        return
    pid = p['id']
    kind = event.get('kind')
    stamp = event.get('timestamp')
    if type(stamp) not in (int,float) or not 0 <= time.time()*1000-stamp < 120_000:
        return
    with LOCK:
        if kind == 'speed':
            live_speed.observe(pid,event.get('fields',{}),stamp)
            b.notify()
            return
        record = relay.record(b,pid)
        if kind == 'begin':
            relay.update(b,pid,upload={},lanTransfer=event['transfer'],lanSession=STATE.get('session'),
                         message='Recibiendo el archivo enviado por Flash Studio',ok=False)
        elif kind in ('rejected','incomplete') and record.get('lanTransfer') == event.get('transfer'):
            relay.update(b,pid,upload={},ok=False,message=event.get('message','Recepción no confirmada'))
        elif kind == 'upload':
            if record.get('lanTransfer') != event.get('transfer'):
                return
            name = event.get('payloadFile','')
            if not path or Path(name).name != name or not name.endswith('.payload'):
                raise ValueError('Copia del envío no válida')
            target = path/name
            if target.is_symlink() or target.stat().st_size > relay.LIMIT:
                raise ValueError('Archivo recibido no compatible')
            data = lan_files.read_bytes(target,relay.LIMIT)
            if len(data) != event.get('bytes') or hashlib.sha256(data).hexdigest() != event.get('sha256'):
                raise ValueError('La copia recibida perdió su integridad')
            relay.capture(b,p,event['name'],data,event.get('baselineJob'),event.get('starts') is True,
                          received_via='passive-lan',lan_session=STATE.get('session'))
            # A capture from an earlier application session must not be rebound.
            relay.update(b,pid,lanSession=STATE.get('session'),receivedVia='passive-lan')
        elif kind == 'start':
            relay.observe_start(b,p,json.dumps({'fileName':event['name']}).encode(),event.get('baselineJob'))


def drain(b):
    path = folder()
    if not path:
        return
    for old in list(CLEANUP):
        try:
            old.unlink(missing_ok=True);CLEANUP.discard(old)
        except OSError:
            pass
    for file in sorted(path.glob('*.event'))[:256]:
        payload = None
        try:
            event = lan_files.read_json(file)
            if not isinstance(event,dict):
                raise ValueError('Evento de recepción no válido')
            name = event.get('payloadFile','')
            if name and Path(name).name == name and name.endswith('.payload'):
                payload = path/name
            if file not in PROCESSED:
                consume(b,event,path)
                PROCESSED.add(file)
        except OSError as error:
            STATE.update(lastIssue='Un archivo de recepción está temporalmente inaccesible; se conserva para reintentar.',
                         lastIOError=lan_files.error_fields(error,'consume-event'))
            break # Preserve this event AND later events in their original order.
        except (ValueError,KeyError,TypeError):
            STATE['lastIssue'] = 'Un envío no se pudo verificar; no se cargó su G-code.'
        try:
            file.unlink(missing_ok=True)
            PROCESSED.discard(file)
            if payload:
                CLEANUP.add(payload)
                try:
                    payload.unlink(missing_ok=True);CLEANUP.discard(payload)
                except OSError:
                    pass
        except OSError as error:
            STATE.update(lastIssue='Esperando liberar un archivo de recepción ya procesado.',
                         lastIOError=lan_files.error_fields(error,'cleanup-event'))
            break


def acquire(b,p,job,filename):
    with LOCK:
        record = relay.record(b,p['id'])
        if record.get('lanSession') != STATE.get('session') or not STATE.get('session'):
            raise ValueError('No hay un envío LAN de esta sesión; continúa la recuperación del trabajo que ya está imprimiendo.')
        r = dict(b.READINGS.get(p['id'],{}))
        name,text,sha = relay.match(b,p,r,job,lan_session=STATE.get('session'))
        if (b.vision.current_job(b,p['id']) != job or not r.get('ok') or r.get('filename') != filename
                or time.time()*1000-r.get('timestamp',0) >= 15000):
            raise ValueError('El trabajo cambió o su lectura caducó; no se vinculó el archivo recibido')
        b.save_gcode(p['id'],name,text,expected_job=job)
        relay.bound(b,p['id'],job,sha)


def shutdown(b, closing=True):
    global CLOSING
    if closing:
        CLOSING = True
    try:
        write_config(b,False)
    except (ValueError,OSError):
        pass


def restart_required(b):
    # Elevation is a user action: an expired/stopped helper must never create
    # another unsolicited UAC dialog. configure(active=True) is explicit retry.
    return False


async def worker(b):
    draining = None
    try:
        while True:
            try:
                if not CLOSING and enabled(b) and any(applies(b,p) for p in b.printers()):
                    if not ATTEMPTED:
                        await asyncio.to_thread(launch,b)
                    # Keep the watchdog alive even while a large accepted file
                    # is being read/verified. Only one ordered drain at a time.
                    write_config(b)
                    if draining is not None and draining.done():
                        completed, draining = draining, None
                        completed.result()
                    if draining is None:
                        draining = asyncio.create_task(asyncio.to_thread(drain,b))
                else:
                    shutdown(b,closing=False)
            except Exception as error:
                STATE.update(state='error',message='Recepción LAN interrumpida ('+type(error).__name__+'). Pulsa Reintentar.')
            await asyncio.sleep(.5)
    finally:
        if draining is not None:
            await asyncio.shield(draining)
