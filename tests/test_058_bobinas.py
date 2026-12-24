"""058: «Es otra bobina» y su color en el Laminador, eliminar, unificar, duplicadas y nombres originales. Sin red ni impresoras."""
import sys, tempfile, time, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import bobinas, costos

P = [dict(id='u1', name='U1')]
ROJO, AZUL, VERDE = '#f02020', '#2040e0', '#20a040'
row = lambda slot, color, material='PLA', **k: dict(dict(slot=slot, color=color, material=material), **k)


class Bobinas058(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.path = Path(self.d.name) / 'b.json'; self.s = bobinas.Store(self.path)

    def tearDown(self):
        self.d.cleanup()

    def ve(self, *rows, t=None):
        t = t or time.time(); self.s.observe('u1', rows, True, t); return self.s.observe('u1', rows, True, t + 20)

    def guarda(self, **k):
        return self.s.save(dict(dict(material='PLA', brand='Generic', color=AZUL, initial=1000, separate=True), **k))['id']

    def gasta(self, grams, rid='r1'):
        now = int(time.time() * 1000) + 1000
        self.s.sync([dict(id=rid, printer='u1', name='Imaquina_6a2b73d70541.gcode', status='printing', firstSeen=now, lastSeen=now, counterObserved=True, partial=False, slots=[dict(slot=1, grams=grams, material='PLA')])], [])

    def test_es_otra_bobina_se_guarda_y_manda_en_el_laminador(self):
        self.ve(row(1, ROJO)); self.ve(row(1, AZUL)); auto = self.s.data['slots']['u1|1']
        self.assertTrue(self.s.asks())
        self.assertEqual(self.s.told('u1'), {})      # sin responder, manda la impresora
        r = self.s.answer(dict(key='u1|1', spool='other', data=dict(material='PETG', finish='', brand='eSun', color='#000080', name='', remaining=750)), P)
        nueva = self.s.data['spools'][r['spool']]
        self.assertNotEqual(r['spool'], auto); self.assertEqual((nueva['material'], nueva['brand'], nueva['color']), ('PETG', 'eSun', '#000080'))
        self.assertEqual(self.s.remaining(r['spool']), 750); self.assertNotIn(auto, self.s.data['spools'])      # la apuntada sola no se queda
        t = self.s.told('u1'); self.assertEqual((t[1]['color'], t[1]['material']), ('#000080', 'PETG'))
        pal = bobinas.with_told(dict(ok=True, available=True, slots=[dict(slot=1, color='#2040e0', material='PLA', selectable=True), dict(slot=2, color='#ffffff', material='PLA')]), t)
        self.assertEqual((pal['slots'][0]['color'], pal['slots'][0]['material'], pal['slots'][1]['color']), ('#000080', 'PETG', '#ffffff'))
        # Sigue igual mientras la impresora diga lo mismo; al cambiar de bobina vuelve a mandar la impresora.
        self.ve(row(1, AZUL)); self.assertIn(1, self.s.told('u1'))
        self.ve(row(1, VERDE)); self.assertEqual(self.s.told('u1'), {})

    def test_sin_lectura_la_paleta_sale_de_lo_indicado(self):
        pal = bobinas.with_told(dict(ok=True, available=False, slots=[]), {2: dict(color='#808000', material='PLA', subType='', vendor='')})
        self.assertTrue(pal['available']); self.assertEqual(pal['slots'][0]['slot'], 2)

    def test_eliminar_conserva_el_consumo(self):
        a = self.guarda(); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.gasta(30)
        self.s.delete(dict(id=a)); self.assertNotIn(a, self.s.data['spools']); self.assertNotIn('u1|1', self.s.data['slots'])
        filas = [r for r in self.s.data['ledger'].values() if r['spool'] == a]
        self.assertEqual(len(filas), 1); self.assertEqual(filas[0]['grams'], 30); self.assertEqual(filas[0]['gone']['number'], 1)
        self.assertEqual(len(bobinas.Store(self.path).view()['ledger']), 1)
        with self.assertRaises(ValueError):
            self.s.delete(dict(id=a))

    def test_unificar(self):
        a = self.guarda(color='#ffffff'); b = self.guarda(color='#fefefe', price=18); c = self.guarda(color='#ffffff', material='PETG')
        self.assertEqual([sorted(g) for g in self.s.twins()], [sorted([a, b])])
        self.s.load(dict(printer='u1', slot=1, spool=b), P); self.gasta(40)
        self.s.merge(dict(keep=a, others=[b], remaining=820))
        self.assertNotIn(b, self.s.data['spools']); self.assertEqual(self.s.remaining(a), 820); self.assertEqual(self.s.data['slots']['u1|1'], a)
        self.assertEqual(self.s.data['spools'][a].get('price'), 18)      # datos que solo tenía la otra
        self.assertTrue(all(r['spool'] == a for r in self.s.data['ledger'].values())); self.assertEqual(self.s.twins(), [])
        self.gasta(50); self.assertEqual(self.s.remaining(a), 810)      # lo nuevo sí se descuenta
        self.assertIn(c, self.s.data['spools'])
        with self.assertRaises(ValueError):
            self.s.merge(dict(keep=a, others=[]))

    def test_no_son_la_misma(self):
        a = self.guarda(); b = self.guarda(); self.assertEqual(len(self.s.twins()), 1)
        self.s.apart(dict(ids=[a, b])); self.assertEqual(self.s.twins(), [])
        x = self.guarda(name='Azul cielo'); y = self.guarda(name='Azul rey')
        self.assertFalse(any(x in g and y in g for g in self.s.twins()))      # nombres distintos: nunca juntas

    def test_nombre_original_del_archivo(self):
        titles = {'6a2b73d70541': 'Llavero uñas seguras · Placa 1'}
        self.assertEqual(costos._shown('Imaquina_6a2b73d70541.gcode', titles), 'Llavero uñas seguras · Placa 1')
        self.assertEqual(costos._shown('pieza.gcode', titles), 'pieza.gcode')


if __name__ == '__main__':
    unittest.main()
