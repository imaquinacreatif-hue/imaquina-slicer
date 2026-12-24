"""Thread-safe startup state read by the splash, independent of backend progress."""
import threading
import time


class StartupStatus:
    def __init__(self, timeout=90):
        self.lock = threading.Lock()
        self.started = time.monotonic()
        self.timeout = timeout
        self.data = dict(state='starting', stage='prepare', message='Preparando el taller')

    def report(self, **fields):
        with self.lock:
            if self.data['state'] != 'starting':
                return
            # Child imports report their own step completion, not completion of the whole app.
            self.data.update({k:v for k,v in fields.items() if k not in ('done','state','url')})

    def fail(self, error):
        with self.lock:
            if self.data['state'] == 'starting':
                self.data.update(state='error', message=str(error), stage='error')

    def ready(self, url):
        with self.lock:
            if self.data['state'] != 'starting':
                return False
            self.data.update(state='ready', message='Abriendo el panel', url=url)
            return True

    def snapshot(self):
        with self.lock:
            seconds = int(time.monotonic()-self.started)
            if self.data['state'] == 'starting' and seconds >= self.timeout:
                self.data.update(state='error', stage='timeout', message='El inicio superó '+str(self.timeout)+' segundos. Cierra esta ventana y consulta los registros de inicio; tus datos se conservaron.')
            return dict(self.data, elapsed=seconds)
