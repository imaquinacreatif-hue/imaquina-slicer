"""062 (render W): con el programa minimizado, las pausas, la IA y los errores salen en una ventana pequeña encima de todo."""
import sys, time, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / 'monitor_core')]
import alerta_escritorio as ae


class Evento(list):
    def __iadd__(self, f):
        self.append(f); return self

    def fire(self):
        for f in self: f()


def ventana():
    return SimpleNamespace(events=SimpleNamespace(minimized=Evento(), restored=Evento(), maximized=Evento()),
                           restore=mock.Mock(), show=mock.Mock(), evaluate_js=mock.Mock())


class Escritorio(unittest.TestCase):
    def test_solo_pausas_ia_y_errores(self):
        rows = [dict(id='1', at=1, kind='fin'), dict(id='2', at=2, kind='pausa'), dict(id='3', at=3, kind='ia'), dict(id='4', at=4, kind='error'), dict(id='5', at=5, kind='bobina')]
        self.assertEqual([r['id'] for r in ae.wanted(rows, set())], ['4', '3', '2'])
        self.assertEqual([r['id'] for r in ae.wanted(rows, {'4'})], ['3', '2'])

    def test_la_ventanita_escapa_el_texto_y_trae_sus_botones(self):
        row = dict(id='x', at=time.time() * 1000, kind='ia', name='<lava>', text='Algo cambió & sigue así')
        page = ae.page(row, incident='abc')
        self.assertIn('&lt;lava&gt;', page); self.assertIn('Algo cambió &amp; sigue así', page)
        for b in ('Abrir', 'No es un fallo', 'Entendido'): self.assertIn(b, page)
        self.assertNotIn('No es un fallo', ae.page(dict(row, kind='pausa')))

    def test_sale_solo_minimizado_y_se_cierra_al_volver(self):
        w = ventana(); wv = SimpleNamespace(create_window=mock.Mock(return_value=SimpleNamespace(load_html=mock.Mock(), destroy=mock.Mock())))
        d = ae.Desktop(wv, w, 'Imaquina'); row = dict(id='p', at=time.time() * 1000, kind='pausa', name='AD5X', text='La impresión está en pausa')
        with mock.patch.object(ae, 'flash') as flash, mock.patch.object(ae, 'corner', return_value=(10, 20)):
            w.events.minimized.fire(); self.assertTrue(d.minimized)
            d.show(row)
            kw = wv.create_window.call_args.kwargs
            self.assertTrue(kw['on_top']); self.assertTrue(kw['frameless']); self.assertFalse(kw['focus']); self.assertEqual((kw['x'], kw['y']), (10, 20))
            flash.assert_called_once()
            d.show(dict(row, id='q')); self.assertEqual(wv.create_window.call_count, 1)      # la siguiente cambia el contenido
            w.events.restored.fire(); self.assertFalse(d.minimized); self.assertIsNone(d.popup)

    def test_abrir_lleva_al_monitor(self):
        w = ventana(); d = ae.Desktop(SimpleNamespace(), w, 'Imaquina'); d.row = dict(printer='u1')
        ae.Actions(d).open()
        w.restore.assert_called_once(); self.assertIn('__imaquinaShowAlert("u1")', w.evaluate_js.call_args[0][0])

    def test_conectada_al_programa(self):
        src = (ROOT / 'windows_desktop.py').read_text(encoding='utf-8')
        self.assertIn('alerta_escritorio.Desktop(webview, window', src)
        self.assertIn('__imaquinaShowAlert', (ROOT / 'web' / 'taller.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
