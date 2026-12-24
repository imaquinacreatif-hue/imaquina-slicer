"""062: con el programa minimizado, las pausas, las detecciones de la IA y los errores de cualquier impresora salen en una
ventana pequeña de Imaquina encima de todo, en la esquina de la pantalla, y el icono de la barra de tareas parpadea
(render W aprobado). «Abrir» trae el programa al Monitor; «No es un fallo» responde a la IA como en el programa;
«Entendido» cierra la ventanita (el aviso sigue en el programa). Vale para todas las impresoras, actuales y futuras.

La lógica (qué avisos, cómo se ven) no necesita ventana y se prueba sola; la ventana la pone windows_desktop."""
import html
import threading
import time

KINDS = ('ia', 'pausa', 'error')
STYLE = dict(ia=('#3a1220', '#ff4d7a', '!', '#fff'), pausa=('#3a2a0c', '#e69c26', '❚❚', '#111'), error=('#2d1430', '#c05bd0', '×', '#fff'))
TITLE = dict(ia='IA: posible fallo', pausa='en pausa', error='error de la impresora')
SIZE = (380, 200)


def wanted(rows, seen):
    """Los avisos nuevos que merecen la ventanita (el más reciente primero)."""
    return [r for r in sorted(rows, key=lambda r: -r.get('at', 0)) if r.get('kind') in KINDS and r.get('id') not in seen]


def page(row, say=lambda t: t, incident=None):
    """La ventanita, con el mismo aspecto que las alertas del programa."""
    bg, border, icon, ink = STYLE[row['kind']]; e = lambda t: html.escape(str(t or ''))
    name = row.get('name') or 'Imaquina Slicer'
    fault = row['kind'] == 'ia' and incident
    buttons = '<button onclick="pywebview.api.open()">%s</button>' % e(say('Abrir'))
    buttons += ('<button onclick="pywebview.api.not_fault()">%s</button>' % e(say('No es un fallo'))) if fault else ''
    buttons += '<button onclick="pywebview.api.dismiss()">%s</button>' % e(say('Entendido'))
    when = time.strftime('%H:%M', time.localtime(row.get('at', time.time() * 1000) / 1000))
    return f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;height:100%;background:#17212c;color:#f1f5f9;font:13px 'Segoe UI Variable Text','Segoe UI',system-ui,sans-serif;overflow:hidden}}
.hd{{display:flex;justify-content:space-between;padding:7px 12px;background:#0f1822;color:#b9c7d4;font-size:12px}}
.hd span:last-child{{cursor:pointer}}.al{{margin:8px;border-radius:10px;padding:10px 12px;background:{bg};border:1px solid {border};display:grid;grid-template-columns:auto 1fr;gap:4px 10px}}
.ic{{grid-row:span 2;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-weight:900;background:{border};color:{ink}}}
b{{font-size:13.5px}}small{{color:#d7e0ea;display:block;margin-top:2px;max-height:48px;overflow:hidden}}
.bt{{display:flex;gap:6px;margin-top:6px}}button{{padding:6px 11px;border-radius:7px;font:700 12px inherit;font-family:inherit;color:#fff;background:#ffffff1c;border:1px solid #ffffff33;cursor:pointer}}
button:first-child{{background:{border};color:{ink};border-color:{border}}}
</style><div class="hd"><span>Imaquina Slicer · {e(say('alerta'))} · {when}</span><span onclick="pywebview.api.dismiss()">✕</span></div>
<div class="al"><span class="ic">{icon}</span><div><b>{e(name)} · {e(say(TITLE[row['kind']]))}</b><small>{e(say(row.get('text')))}</small></div>
<div class="bt" style="grid-column:2">{buttons}</div></div>"""


def corner(size=SIZE, margin=16):
    """Esquina de abajo a la derecha del área de trabajo (sin tapar la barra de tareas)."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT(); ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
        return r.right - size[0] - margin, r.bottom - size[1] - margin
    except Exception:
        return None, None


def flash(window, title):
    """Hace parpadear el icono del programa en la barra de tareas hasta que se abra."""
    try:
        import ctypes
        from ctypes import wintypes
        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        if not hwnd:
            return

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.UINT), ('hwnd', wintypes.HWND), ('dwFlags', wintypes.DWORD), ('uCount', wintypes.UINT), ('dwTimeout', wintypes.DWORD)]
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x3 | 0xC, 0, 0)   # bandeja y título, hasta que vuelva al frente
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        pass


class Desktop:
    """Vigila los avisos del servicio y, si la ventana principal está minimizada, enseña la ventanita."""

    def __init__(self, webview, window, title, say=lambda t: t):
        self.webview = webview; self.window = window; self.title = title; self.say = say
        self.minimized = False; self.popup = None; self.row = None; self.seen = set(); self.since = int(time.time() * 1000)
        self.lock = threading.Lock(); self.stop = threading.Event()
        window.events.minimized += lambda *a: setattr(self, 'minimized', True)
        window.events.restored += self._restored
        window.events.maximized += self._restored

    def _restored(self, *a):
        self.minimized = False; self.close()

    def start(self):
        threading.Thread(target=self._loop, name='Imaquina-alerta-escritorio', daemon=True).start()

    def _loop(self):
        import avisos
        while not self.stop.wait(1.):
            try:
                rows = avisos.recent(self.since)['rows']
                new = wanted(rows, self.seen)
                for r in rows:
                    self.seen.add(r['id']); self.since = max(self.since, r['at'])
                if new and self.minimized:
                    self.show(new[0])
            except Exception:
                pass

    def incident(self, row):
        try:
            import vision
            item = vision.INCIDENTS.get(row.get('printer'))
            return item.id if item is not None and item.status not in ('closed', 'acknowledged') else None
        except Exception:
            return None

    def show(self, row):
        with self.lock:
            self.row = row; content = page(row, self.say, self.incident(row))
            if self.popup is not None:
                try:
                    self.popup.load_html(content); return
                except Exception:
                    self.popup = None
            x, y = corner()
            self.popup = self.webview.create_window('Imaquina Slicer · alerta', html=content, width=SIZE[0], height=SIZE[1], x=x, y=y,
                                                    resizable=False, frameless=True, on_top=True, focus=False, background_color='#17212c', js_api=Actions(self))
        flash(self.window, self.title)

    def close(self):
        with self.lock:
            popup, self.popup = self.popup, None
        if popup is not None:
            try:
                popup.destroy()
            except Exception:
                pass


class Actions:
    """Lo que hacen los botones de la ventanita."""

    def __init__(self, desk):
        self._desk = desk

    def open(self):
        d = self._desk; row = d.row or {}
        try:
            d.window.restore(); d.window.show()
            d.window.evaluate_js('window.__imaquinaShowAlert&&window.__imaquinaShowAlert(%s)' % __import__('json').dumps(row.get('printer')))
        except Exception:
            pass
        d.close()

    def not_fault(self):
        d = self._desk; uid = d.incident(d.row or {})
        if uid:
            try:
                d.window.evaluate_js("api('/slicer-api/guard',{id:%s,answer:'ok'})" % __import__('json').dumps(uid))
            except Exception:
                pass
        d.close()

    def dismiss(self):
        self._desk.close()
