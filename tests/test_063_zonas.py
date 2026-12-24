"""063: la vigilancia de Imaquina respeta las zonas que la persona excluyó («Excluir zonas IA»), en todas las impresoras."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import numpy as np
import escena, failure_guard
from test_042 import Escena as Base


class Zonas(unittest.TestCase):
    imagen = Base.imagen

    def correr(self, cambio, exclude=None, box=None):
        s = escena.Scene(started=-escena.WARM); hits = []
        for i in range(240):
            t = i * 4.; r = s.add(self.imagen(t, cambio if t >= 480 else None), t, exclude=exclude, box=box)
            if r: hits.append((t, r))
        return hits

    def test_cambio_dentro_de_una_zona_excluida_no_avisa(self):
        self.assertTrue(self.correr('cinta'))                                           # sin zona: avisa
        self.assertEqual(self.correr('cinta', [dict(x=.68, y=.5, w=.32, h=.5)]), [])     # la cinta, en una zona excluida

    def test_fuera_de_la_zona_sigue_vigilando(self):
        hits = self.correr('caida', [dict(x=.68, y=.5, w=.32, h=.5)])                    # zona a la derecha, la torre cae a la izquierda
        self.assertTrue(hits); self.assertLess(hits[0][1][0][0], 170 / 640)

    def test_cubierta(self):
        z = [dict(x=0, y=.4, w=.2, h=.6)]
        self.assertGreater(failure_guard.covered(z, dict(x=0, y=.45, w=.05, h=.5)), .9)   # el borde de la máquina, dentro
        self.assertEqual(failure_guard.covered(z, dict(x=.5, y=.5, w=.1, h=.1)), 0.)
        self.assertEqual(failure_guard.covered([], dict(x=0, y=0, w=1, h=1)), 0.)

    def test_no_avisa_lo_que_cae_en_una_zona_excluida(self):
        b = SimpleNamespace(notify=mock.Mock()); s = dict(raised=set(), recheck=1)
        with mock.patch.object(failure_guard, 'zones_of', return_value=[dict(x=0, y=.4, w=.2, h=.6)]):
            failure_guard.alarm(b, dict(id='u1'), 'job', s, 'changed', b'', dict(x=0, y=.45, w=.05, h=.5))
        b.notify.assert_not_called(); self.assertEqual(s['raised'], set()); self.assertNotIn('recheck', s)


class Caja(unittest.TestCase):
    """063 (opción 1): con la cámara calibrada, lo que queda fuera de la caja de impresión (máquina, exterior) no da alarma."""
    imagen = Base.imagen
    correr = Zonas.correr
    IZQUIERDA = [[0, 0], [.6, 0], [.6, 1], [0, 1]]           # la cama y su volumen ocupan la parte izquierda de la imagen

    def test_fuera_de_la_caja_no_avisa(self):
        self.assertTrue(self.correr('cinta'))                                  # sin caja: la cinta (a la derecha) avisa
        self.assertEqual(self.correr('cinta', box=self.IZQUIERDA), [])

    def test_dentro_de_la_caja_sigue_vigilando(self):
        hits = self.correr('caida', box=self.IZQUIERDA)
        self.assertTrue(hits); self.assertLess(hits[0][1][0][0], 170 / 640)

    def test_sin_caja_o_caja_rara_mira_todo(self):
        self.assertIsNone(escena.inside(None)); self.assertIsNone(escena.inside([[0, 0], [1, 1]]))
        self.assertTrue(self.correr('cinta', box=None))

    def pista(self, up=(0, -1., 0)):
        H = np.array([[1., 0, 190], [0, 1., 110], [0, 0, 1]])
        return SimpleNamespace(bed=(256., 256.), H=H, up=np.array(up), shape=(480, 640), lens=SimpleNamespace(k=0))

    def caja(self, track, s=None):
        s = {} if s is None else s
        with mock.patch.object(failure_guard.bed_tracker, 'tracker', return_value=(track, None) if track else None):
            return failure_guard.print_box(object(), dict(id='u1'), s)

    def test_caja_de_la_calibracion(self):
        box = np.array(self.caja(self.pista()))
        self.assertGreaterEqual(box[:, 0].min(), 190 / 640 - 1e-6); self.assertLessEqual(box[:, 0].max(), 446 / 640 + 1e-6)   # ancho de la cama
        self.assertLess(box[:, 1].min(), 110 / 480)                                                                           # con altura

    def test_sin_calibrar_descuadrada_o_rara_no_recorta(self):
        self.assertIsNone(self.caja(None))
        self.assertIsNone(self.caja(self.pista(), dict(piece=SimpleNamespace(off=True))))
        self.assertIsNone(self.caja(self.pista(up=(0, 0, -1.))))       # puntos detrás de la cámara: la cuenta no es fiable


if __name__ == '__main__':
    unittest.main()
