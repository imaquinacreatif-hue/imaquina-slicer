"""037: bobinas leídas de cada impresora, inventario, segunda revisión de la vigilancia y 5 pitidos. Sin red ni impresoras."""
import sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import avisos, bobinas, vision
import failure_guard as fg

P = [dict(id='u1', name='U1')]
ROJO, AZUL, NEGRO = '#f02020', '#2040e0', '#101010'
row = lambda slot, color, material='PLA', **k: dict(dict(slot=slot, color=color, material=material), **k)


class Leidas(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.s = bobinas.Store(Path(self.d.name) / 'b.json')

    def tearDown(self):
        self.d.cleanup()

    def ve(self, *rows, t=None, seconds=20, printing=True):
        t = t or time.time(); self.s.observe('u1', rows, printing, t); return self.s.observe('u1', rows, printing, t + seconds)

    def at(self, slot):
        return self.s.data['slots'].get('u1|%d' % slot)

    def guarda(self, **k):
        return self.s.save(dict(dict(material='PLA', brand='', color=AZUL, initial=1000, separate=True), **k))['id']

    def gasta(self, grams, rid='r1', first=None, slot=1):
        now = int(time.time() * 1000) + 1000
        self.s.sync([dict(id=rid, printer='u1', name='x', status='printing', progress=50, firstSeen=first or now, lastSeen=now, counterObserved=True, partial=False, slots=[dict(slot=slot, grams=grams)])], [])

    def test_primera_lectura(self):
        self.ve(row(1, ROJO), row(2, NEGRO, 'PETG')); v = self.s.data['spools']
        self.assertEqual({v[self.at(1)]['material'], v[self.at(2)]['material']}, {'PLA', 'PETG'}); self.assertTrue(all(x['unknown'] for x in v.values())); self.assertEqual(self.s.asks(), [])
        self.s.save(dict(id=self.at(1), remaining=400)); self.assertEqual(self.s.remaining(self.at(1)), 400); self.assertNotIn('unknown', v[self.at(1)])
        n = len(v); self.ve(row(1, ROJO), row(2, NEGRO, 'PETG')); self.assertEqual(len(v), n)

    def test_cambio_toma_del_inventario_y_devuelve(self):
        azul = self.guarda(remaining=700); self.ve(row(1, ROJO)); rojo = self.at(1); self.s.save(dict(id=rojo, remaining=500)); self.gasta(20)
        self.ve(row(1, AZUL), t=time.time() + 100); self.assertEqual(self.at(1), azul); self.assertEqual([(a['spool'], a['previous']) for a in self.s.asks()], [(azul, rojo)])
        self.assertEqual(self.s.remaining(rojo), 480); self.s.answer(dict(key='u1|1'), P); self.assertEqual(self.s.asks(), [])
        self.ve(row(1, ROJO), t=time.time() + 200); self.assertEqual(self.at(1), rojo)      # vuelve la misma, con lo que le quedaba
        self.assertEqual(self.s.remaining(rojo), 480)

    def test_cambio_a_mitad_descuenta_de_las_dos(self):
        azul = self.guarda(remaining=700); self.ve(row(1, ROJO)); rojo = self.at(1); self.s.save(dict(id=rojo, remaining=500)); self.gasta(20)
        self.ve(row(1, AZUL)); self.gasta(20); self.gasta(50); self.assertEqual((self.s.remaining(rojo), self.s.remaining(azul)), (480, 670))

    def test_no_era_esa(self):
        a, c = self.guarda(remaining=300), self.guarda(remaining=900); self.ve(row(1, ROJO)); self.ve(row(1, AZUL)); puesta = self.at(1); otra = {a, c} - {puesta}; otra = otra.pop()
        antes = self.s.remaining(puesta); antes2 = self.s.remaining(otra); self.gasta(30); self.s.answer(dict(key='u1|1', spool=otra), P)
        self.assertEqual((self.at(1), self.s.remaining(puesta), self.s.remaining(otra)), (otra, antes, antes2 - 30)); self.gasta(40); self.assertEqual(self.s.remaining(otra), antes2 - 40)

    def test_es_nueva(self):
        a = self.guarda(remaining=300); self.ve(row(1, ROJO)); self.ve(row(1, AZUL)); self.assertEqual(self.at(1), a); self.s.answer(dict(key='u1|1', spool='new'), P)
        self.assertNotEqual(self.at(1), a); self.assertTrue(self.s.data['spools'][self.at(1)]['unknown']); self.assertEqual(self.s.remaining(a), 300)

    def test_lectura_de_un_instante_no_cambia(self):
        self.ve(row(1, ROJO)); rojo = self.at(1); t = time.time(); self.s.observe('u1', [row(1, AZUL)], True, t); self.s.observe('u1', [row(1, ROJO)], True, t + 3); self.s.observe('u1', [row(1, AZUL)], True, t + 14); self.assertEqual(self.at(1), rojo)

    def test_vacia_vuelve_al_inventario(self):
        self.ve(row(1, ROJO)); rojo = self.at(1); self.ve(row(1, ROJO, present=False), seconds=30); self.assertEqual(self.at(1), rojo); self.ve(row(1, ROJO, present=False), seconds=70); self.assertIsNone(self.at(1)); self.assertIn(rojo, self.s.data['spools'])

    def test_sin_lectura_no_se_toca(self):
        self.ve(row(1, ROJO)); rojo = self.at(1); self.ve(seconds=900, printing=False); self.assertEqual(self.at(1), rojo)

    def test_no_toma_otro_material_ni_una_puesta(self):
        self.guarda(material='PETG'); self.ve(row(1, AZUL), row(2, AZUL)); self.assertNotEqual(self.at(1), self.at(2)); self.assertEqual({self.s.data['spools'][self.at(i)]['material'] for i in (1, 2)}, {'PLA'})

    def test_quitada_a_mano_no_vuelve_sola(self):
        self.ve(row(1, ROJO)); self.s.load(dict(printer='u1', slot=1, spool=None), P); self.ve(row(1, ROJO)); self.assertIsNone(self.at(1)); self.ve(row(1, AZUL)); self.assertIsNotNone(self.at(1))

    def test_sin_peso_no_avisa_de_poco(self):
        self.ve(row(1, ROJO)); self.s.sync([], []); self.gasta(990); self.assertFalse(any('low' in str(x) for x in [self.s.check('u1', dict(stats=dict(filamentG=[500])))['rows']])); self.assertEqual(self.s.check('u1', dict(stats=dict(filamentG=[500])))['rows'], [])

    def test_marca_y_tipo_de_la_impresora(self):
        """038: lo que informa la U1 (marca y tipo) llena la bobina, también las que se leyeron antes sin esos datos."""
        self.ve(row(1, ROJO)); sid = self.at(1); s = self.s.data['spools'][sid]; self.s.save(dict(id=sid, remaining=800))
        self.ve(row(1, ROJO, vendor='Generic', subType='Matt'))
        v = self.s.data['spools'][self.at(1)]; self.assertEqual((self.at(1), v['brand'], v['finish'], self.s.remaining(sid)), (sid, 'Generic', 'Matte', 800))

    def test_marca_escrita_antes_no_se_pisa(self):
        self.ve(row(1, ROJO)); sid = self.at(1); self.s.data['spools'][sid]['brand'] = 'Escrita en la 037'
        self.ve(row(1, ROJO, vendor='Generic', subType='Silk')); v = self.s.data['spools'][sid]; self.assertEqual((v['brand'], v['finish']), ('Escrita en la 037', 'Silk'))

    def test_bambu_marca_y_tipo(self):
        rows = [dict(slot=1, material='PLA'), dict(slot=2, material='PLA')]
        bobinas.bambu_detail(dict(ams=dict(ams=[dict(id='0', tray=[dict(id='0', tray_type='PLA', tray_sub_brands='PLA Matte'), dict(id='1', tray_type='PLA', tray_sub_brands='Support for PLA')])])), rows)
        self.assertEqual([x['subType'] for x in rows], ['Matte', 'Support for PLA'])

    def test_lo_editado_no_se_pisa(self):
        self.ve(row(1, ROJO, vendor='Generic', subType='Silk')); sid = self.at(1); self.s.save(dict(id=sid, material='PLA', finish='Silk', brand='Marca mía')); self.ve(row(1, ROJO, vendor='Generic', subType='Silk')); self.assertEqual(self.s.data['spools'][sid]['brand'], 'Marca mía')

    def test_mismo_color_distinto_tipo_es_otra(self):
        self.ve(row(1, ROJO, subType='Matt')); a = self.at(1); self.ve(row(1, ROJO, subType='Silk')); self.assertNotEqual(self.at(1), a)

    def test_no_se_repite(self):
        a = self.guarda(finish='Silk'); r = self.s.save(dict(material='PLA Silk', color=AZUL, brand='')); self.assertEqual(r.get('duplicate'), a); self.assertEqual(len(self.s.data['spools']), 1)
        self.assertNotIn('duplicate', self.s.save(dict(material='PLA', finish='Matte', color=AZUL, brand='')))

    def test_nombres_unificados(self):
        for dicho, queda in ((('SILK', ''), ('PLA', 'Silk')), (('PLA-CF', ''), ('PLA', 'CF')), (('PLA', 'Matt'), ('PLA', 'Matte')), (('PETG HF', ''), ('PETG', 'HF')), (('PLA+', ''), ('PLA', 'Plus')), (('PET', ''), ('PET', ''))):
            self.assertEqual(bobinas.unify(*dicho), queda)

    def test_paleta_u1(self):
        import printer_palette
        r = printer_palette.u1_palette(dict(print_task_config=dict(filament_exist=[True] * 4, filament_vendor=['Generic'] * 4, filament_type=['PLA'] * 4, filament_sub_type=['', 'Basic', 'Matt', 'Silk'], filament_color_rgba=['1B5E20FF', 'BCBCBCFF', '161616FF', 'BCBCBCFF'])))
        self.assertEqual([x['subType'] for x in r], ['', 'Basic', 'Matt', 'Silk'])

    def test_categorias(self):
        self.assertEqual([bobinas.category(x) for x in ('PLA', 'PLA+', 'PLA Silk', 'PETG-CF', 'ASA', 'TPU 95A', 'PA-CF', 'raro')], ['PLA', 'PLA', 'SILK', 'FIBRA', 'ASA', 'TPU', 'FIBRA', 'OTROS'])


class Alerta(unittest.TestCase):
    def setUp(self):
        vision.INCIDENTS.clear(); avisos.RECENT.clear(); self.b = mock.Mock(); self.p = dict(id='p', name='P'); self.s = dict(raised=set())

    tearDown = lambda self: vision.INCIDENTS.clear()

    def test_falsa_alarma_se_olvida(self):
        fg.raise_event(self.b, self.p, 'j', self.s, 'lost', b'x', None); self.assertFalse(vision.INCIDENTS); self.s['recheck']['at'] -= 6
        for _ in range(3):
            fg.recheck(self.b, self.p, 'j', self.s, 'watching', b'x', None)
        self.assertNotIn('recheck', self.s); self.assertFalse(vision.INCIDENTS); fg.raise_event(self.b, self.p, 'j', self.s, 'lost', b'x', None); self.assertNotIn('recheck', self.s)

    def test_antes_de_5_segundos_no(self):
        fg.raise_event(self.b, self.p, 'j', self.s, 'lost', b'x', None); fg.recheck(self.b, self.p, 'j', self.s, 'lost', b'x', None); self.assertFalse(vision.INCIDENTS)

    def test_secuencia_hasta_la_pausa(self):
        """040: 5 pitidos, 3 minutos mirando, 5 avisos cada 20 s y la pausa."""
        fg.raise_event(self.b, self.p, 'j', self.s, 'missing', b'x', None); self.s['recheck']['at'] -= 6; fg.recheck(self.b, self.p, 'j', self.s, 'missing', b'x', None); i = vision.INCIDENTS['p']; n = []; pausa = None
        import desktop_audio
        d = desktop_audio.DesktopAudio(lambda: fg.alerts(now[0]), play=lambda w: n.append(round(now[0] - i.started, 1))); now = [0]
        for k in range(3000):
            now[0] = i.started + k / 10
            if k % 40 == 0:
                i.vote(True, now[0])
            if pausa is None and i.tick(now[0]):
                pausa = k / 10
            d.tick()
        self.assertEqual(n, [0, 3, 6, 9, 12, 180, 200, 220, 240, 260]); self.assertEqual(pausa, 280)

    def test_atendida_no_suena_ni_pausa(self):
        fg.alarm(self.b, self.p, 'j', self.s, 'lost', b'x', None); i = vision.INCIDENTS['p']; i.acknowledge(); self.assertFalse(i.tick(i.started + 400))
        fg.raise_event(self.b, self.p, 'j', self.s, 'lost', b'x', None); self.assertNotIn('recheck', self.s)      # no insiste en lo mismo


class AlAire(unittest.TestCase):
    """El cabezal sigue subiendo y la pieza no: se detecta aunque la calibración esté girada."""
    GIRADA = (20, 60, 70, 180)

    def corre(self, hasta, box, plan, pasos=range(4, 110, 3)):
        from tests import test_vigilancia_036 as v
        r = v.Run(plan); r.go(8, 1, boxes=[(*box, .4)]); out = []
        for c in pasos:
            out.append(r.go(2, c, boxes=[(*box, min(c, hasta) * .4)], tz=-c * .1))
        return out

    def test_se_detecta_con_calibracion_girada(self):
        from tests import test_vigilancia_036 as v
        out = self.corre(16, (80, 70, 140, 130), v.block(*self.GIRADA, n=120)); self.assertIn('stalled', out)

    def test_se_detecta_bien_calibrada(self):
        from tests import test_vigilancia_036 as v
        out = self.corre(16, v.PIEZA, v.block(*v.PIEZA, n=120)); self.assertIn('stalled', out)

    def test_normal_no_avisa(self):
        from tests import test_vigilancia_036 as v
        for plan in (v.block(*self.GIRADA, n=120), v.block(*v.PIEZA, n=120)):
            out = self.corre(999, v.PIEZA, plan); self.assertNotIn('stalled', out)

    def test_pieza_baja_terminada_no_avisa(self):
        """Una pieza ancha y baja con una torre fina encima: el G-code ya no pide que crezca todo."""
        from tests import test_vigilancia_036 as v
        plan = v.block(*v.PIEZA, n=120); torre = v.block(105, 95, 115, 105, n=120); plan = plan[:16] + torre[16:]
        out = self.corre(16, v.PIEZA, plan); self.assertNotIn('stalled', out)


if __name__ == '__main__':
    unittest.main(verbosity=2)
