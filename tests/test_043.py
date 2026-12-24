"""043: genéricos del programa oficial, costos en vivo y «pieza suelta» solo viendo la cama."""
import json, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core'), str(R / 'tests')]


class Condicion(unittest.TestCase):
    def test_condiciones(self):
        from profile_catalog import condition_ok
        c5 = 'not ((printer_model == "Flashforge Creator 5" or printer_model == "Flashforge Creator 5 Pro") and printer_variant == "0.25")'
        self.assertTrue(condition_ok(c5, dict(printer_model='Flashforge AD5X', printer_variant='0.4')))
        self.assertFalse(condition_ok(c5, dict(printer_model='Flashforge Creator 5', printer_variant='0.25')))
        self.assertTrue(condition_ok(c5, dict(printer_model='Flashforge Creator 5', printer_variant='0.4')))
        self.assertTrue(condition_ok('nozzle_diameter[0]==0.4', dict(nozzle_diameter=['0.4'])))
        self.assertTrue(condition_ok('printer_notes=~/.*U1.*/', dict(printer_notes='x U1 y')))
        self.assertTrue(condition_ok('', {}))
        self.assertFalse(condition_ok('((( nada', {}))      # lo que no se entiende: no se muestra


class Genericos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from profile_catalog import Catalog
        cls.c = Catalog()

    def test_ad5x_tiene_genericos_del_programa_oficial(self):
        o = self.c.options('Flashforge AD5X'); names = {f['name']: f for f in o['filaments']}
        for n in ('Generic PETG @System', 'Generic PLA @System', 'Generic ABS @System', 'Generic TPU @System'):
            self.assertIn(n, names); self.assertTrue(names[n].get('generic'))
        self.assertIn('Flashforge HS PETG @FF AD5X', names)      # los de la marca siguen ahí
        self.assertFalse(names['Flashforge HS PETG @FF AD5X'].get('generic'))

    def test_hereda_de_su_biblioteca_y_no_de_la_marca(self):
        o = self.c.options('Flashforge AD5X'); f = next(x for x in o['filaments'] if x['name'] == 'Generic PETG @System')
        v = self.c.item(f['id'], 'filament')      # Flash Studio: Generic PETG @System = 255 °C, flujo 1 (los de la marca son otros)
        self.assertEqual(v['nozzle_temperature'], ['255']); self.assertEqual(v['filament_flow_ratio'], ['1'])

    def test_todas_las_impresoras_de_marcas_con_biblioteca(self):
        """Regla: todas las impresoras de la marca (las de ahora y las que se agreguen) reciben los genéricos de su programa."""
        origen = json.loads((R / 'catalog' / 'origen.json').read_text(encoding='utf-8'))
        con = {m for m, v in origen.items() if v.get('biblioteca')}
        self.assertTrue({'Flashforge', 'Snapmaker'} <= con)
        vistos = 0
        for k, r in self.c.items.items():
            if r['kind'] != 'machine' or r['vendor'] not in con or r['value'].get('instantiation') in ('false', False) or 'nozzle' not in r['name'].lower():
                continue
            d = self.c.resolve(k); o = self.c.options(d.get('printer_model'), k); vistos += 1
            gen = [f['name'] for f in o['filaments'] if f.get('generic')]
            chico = r['vendor'] == 'Flashforge' and d.get('printer_model') in ('Flashforge Creator 5', 'Flashforge Creator 5 Pro') and str(d.get('printer_variant')) == '0.25'
            self.assertEqual(bool(gen), not chico, r['name'])
            if o['filaments']:      # el perfil por defecto sigue siendo el de la marca
                self.assertFalse(o['filaments'][0].get('generic'), r['name'])
            brand = [f.get('generic', False) for f in o['filaments']]
            self.assertEqual(brand, sorted(brand), r['name'])      # los genéricos de biblioteca, al final
        self.assertGreater(vistos, 10)

    def test_u1_conserva_sus_genericos_de_marca(self):
        o = self.c.options('Snapmaker U1'); names = [f['name'] for f in o['filaments']]
        self.assertIn('Generic PETG @U1 0.4 nozzle', names); self.assertIn('Generic PETG @System', names)


class Costos(unittest.TestCase):
    def test_por_hora(self):
        import costos
        h = costos.hourly(dict(price=1200, lifeHours=3000, watts=200, kwh=.1, maintenancePct=15, partsPct=10))
        self.assertAlmostEqual(h['wear'], .4); self.assertAlmostEqual(h['power'], .02); self.assertAlmostEqual(h['maintenance'], .06); self.assertAlmostEqual(h['parts'], .04)

    def test_guardar_y_ver_en_vivo(self):
        import costos, bobinas, consumo_vivo
        with tempfile.TemporaryDirectory() as d:
            p = dict(id='p1', name='lava', model='U1')
            b = SimpleNamespace(DATA=Path(d), printers=lambda: [p], printer=lambda i: p if i == 'p1' else None,
                                READINGS={'p1': dict(ok=True, status='printing', elapsed=7200, remaining=3600, filename='a.gcode', slots=[dict(slot=1, material='PLA', color='#101010')])})
            with self.assertRaises(ValueError):
                costos.save(b, dict(printer='p1', price='x'))
            costos.save(b, dict(printer='p1', price=1200, lifeHours=3000, watts=200, kwh=.1, maintenancePct=15, partsPct=10, currency='CAD'))
            store = dict(spools=[dict(id='s1', price=25., initial=1000., number=1, color='#101010', brand='Generic', material='PLA')], slots={'p1|1': 's1'})
            old_open, old_cur = bobinas.open_store, consumo_vivo.current
            bobinas.open_store = lambda _d: SimpleNamespace(view=lambda: store)
            consumo_vivo.current = lambda b, jobs: {('p1', 1): dict(grams=100., total=150., percent=66.7)}
            try:
                v = costos.view(b, SimpleNamespace(lock=__import__('threading').RLock(), jobs={}))
            finally:
                bobinas.open_store, consumo_vivo.current = old_open, old_cur
            self.assertEqual(v['currency'], 'CAD'); live = v['printing']['p1']
            self.assertAlmostEqual(live['filament'][0]['cost'], 2.5); self.assertTrue(live['priced'])
            self.assertAlmostEqual(sum(live['time'].values()), .52 * 2)
            self.assertAlmostEqual(live['now'], 2.5 + 1.04); self.assertAlmostEqual(live['end'], 3.75 + .52 * 3)


class SoloViendoLaCama(unittest.TestCase):
    """Con la cama fuera de la imagen (supuesta por la altura) no se decide «pieza suelta»; viéndola, sí."""

    def corrida(self, sighted):
        import test_vigilancia_036 as v
        import failure_guard as fg

        class Run(v.Run):
            def go(self, ticks, completed, **kw):
                out = None
                for i in range(ticks):
                    self.n += 1; img = v.scene(head=v.HEADS[self.n % 8], seed=self.n, **kw)
                    pose, score = self.t.locate(img)
                    seen = getattr(self.t, 'sighted', True) and (sighted or self.n <= 24)
                    out = 'searching' if pose is None or not self.p.add(img, pose, seen) else self.p.step(completed)[0]
                    self.seen.append(out)
                return out
        r = Run(v.block(*v.PIEZA)); r.go(8, 1, boxes=[(*v.PIEZA, .4)]); r.go(16, 12, boxes=[(*v.PIEZA, 4.8)])
        self.assertTrue(r.p.healthy); r.p.since -= fg.WARM + 1
        return [r.go(1, 13, boxes=[(150, 150, 205, 205, 5)]) for _ in range(26)]

    def test_viendo_la_cama_avisa(self):
        self.assertIn('lost', self.corrida(True))

    def test_cama_supuesta_no_avisa(self):
        self.assertNotIn('lost', self.corrida(False))


if __name__ == '__main__':
    unittest.main()
