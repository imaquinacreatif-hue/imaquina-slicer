"""056: no se envía otro trabajo mientras la impresora trabaja (la pausa también cuenta). Solo lecturas ya guardadas."""
import time, unittest
import print_transport as t

class Ocupada(unittest.TestCase):
    def lectura(self, status, edad=0, ok=True):
        return dict(ok=ok, status=status, timestamp=time.time() * 1000 - edad)
    def test_trabajando_bloquea(self):
        for st in ('printing', 'heating', 'preparing', 'busy'):
            self.assertIn('trabajando', t.printer_busy(self.lectura(st)), st)
    def test_pausa_bloquea(self):
        self.assertIn('pausa', t.printer_busy(self.lectura('paused')))
    def test_disponible_no_bloquea(self):
        for st in ('idle', 'complete', 'error', 'offline', None):
            self.assertEqual(t.printer_busy(self.lectura(st)), '', st)
    def test_lectura_vieja_o_sin_dato_no_bloquea(self):
        self.assertEqual(t.printer_busy(self.lectura('printing', edad=600000)), '')
        self.assertEqual(t.printer_busy(self.lectura('printing', ok=False)), '')
        self.assertEqual(t.printer_busy({}), '')
        self.assertEqual(t.printer_busy(None), '')

if __name__ == '__main__':
    unittest.main()
