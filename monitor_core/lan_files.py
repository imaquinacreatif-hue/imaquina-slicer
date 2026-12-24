"""Small LAN IPC files: atomic publication and Windows delete-sharing readers.

No ACL changes, privileges, network calls or arbitrary shell commands.
"""
import ctypes, json, os, time, uuid
from pathlib import Path


def retry(operation):
    for attempt in range(21):
        try:
            return operation()
        except PermissionError:
            if attempt == 20:
                raise
            time.sleep(.01)


def _windows_open(path):
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,
                       wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    # GENERIC_READ; FILE_SHARE_READ|WRITE|DELETE; OPEN_EXISTING.
    handle = create(str(path),0x80000000,7,None,3,0x80,None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except Exception:
        close(handle)
        raise
    try:
        return os.fdopen(fd,'rb') # The file now owns the OS handle.
    except Exception:
        os.close(fd)
        raise


def read_bytes(path, limit=2_000_000):
    path = Path(path)
    def read():
        with (_windows_open(path) if os.name=='nt' else path.open('rb')) as file:
            data = file.read(limit+1)
        if len(data)>limit:
            raise ValueError('Archivo de recepción excede el límite permitido')
        return data
    return retry(read)


def read_json(path):
    return json.loads(read_bytes(path).decode('utf-8'))


def atomic(path, value):
    path = Path(path)
    temp = path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        data = json.dumps(value,ensure_ascii=False).encode('utf-8')
        retry(lambda:temp.write_bytes(data))
        retry(lambda:temp.replace(path))
    finally:
        try:
            temp.unlink(missing_ok=True)
        except PermissionError:
            pass # A scanner can still hold this private temporary file briefly.


def error_fields(error, phase):
    # Keep codes and operation, never exception text containing paths/credentials.
    return dict(errorType=type(error).__name__,phase=phase,
                winerror=getattr(error,'winerror',None),errno=getattr(error,'errno',None))


def queue_size(folder):
    total = 0
    for file in folder.iterdir():
        try:
            if file.is_file():
                total += file.stat().st_size
        except FileNotFoundError:
            continue # The desktop may have drained this event concurrently.
    return total
