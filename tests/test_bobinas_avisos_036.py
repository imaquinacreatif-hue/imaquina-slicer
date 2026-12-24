"""036: consumo de bobinas (sin descontar dos veces) y avisos (estados, cifrado Web Push, emparejamiento). Sin red."""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import avisos, bobinas

P = [dict(id='u1', name='U1'), dict(id='x', name='X')]


class Bobinas(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.path = Path(self.d.name) / 'bobinas.json'; self.s = bobinas.Store(self.path)

    def tearDown(self):
        self.d.cleanup()

    def bobina(self, **k):
        return self.s.save(dict(dict(material='PLA', brand='Marca', color='#ff0000', initial=1000, separate=True), **k))['id']

    def run_(self, rid='r1', grams=20., **k):
        now = int(time.time() * 1000) + 1000
        return dict(dict(id=rid, printer='u1', name='pieza.3mf', status='printing', progress=50, firstSeen=now, lastSeen=now, counterObserved=True, partial=False, slots=[dict(slot=1, grams=grams, material='PLA')]), **k)

    def test_se_descuenta_una_sola_vez(self):
        sid = self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=sid), P)
        for g in (5, 12, 20, 20, 20):
            self.s.sync([self.run_(grams=g)], [])
        self.assertEqual(self.s.remaining(sid), 980)
        self.assertEqual(bobinas.Store(self.path).remaining(sid), 980)      # sigue igual al reabrir

    def test_lo_anterior_no_cuenta(self):
        sid = self.bobina(); old = self.run_(firstSeen=1, lastSeen=2, finished=2, status='completed'); self.s.load(dict(printer='u1', slot=1, spool=sid), P)
        self.s.sync([old], []); self.assertEqual(self.s.remaining(sid), 1000)

    def test_puesta_a_mitad(self):
        sid = self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=sid), P); r = dict(firstSeen=1)
        self.s.sync([self.run_(grams=30, **r)], []); self.s.sync([self.run_(grams=45, **r)], []); self.assertEqual(self.s.remaining(sid), 985)

    def test_cambiar_de_bobina_no_mueve_lo_gastado(self):
        a, c = self.bobina(), self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.s.sync([self.run_()], [])
        self.s.load(dict(printer='u1', slot=1, spool=c), P); self.s.sync([self.run_('r2', 7)], []); self.assertEqual((self.s.remaining(a), self.s.remaining(c)), (980, 993))

    def test_una_bobina_en_un_solo_sitio(self):
        a = self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.s.load(dict(printer='x', slot=2, spool=a), P); self.assertEqual(self.s.data['slots'], {'x|2': a})

    def test_pesar_pone_el_nuevo_punto_de_partida(self):
        a = self.bobina(tare=200); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.s.sync([self.run_()], [])
        self.s.weigh(dict(id=a, gross=700)); self.assertEqual(self.s.remaining(a), 500); self.s.sync([self.run_(grams=26)], []); self.assertEqual(self.s.remaining(a), 494)

    def test_corregir_queda_fijo(self):
        a = self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.s.sync([self.run_()], []); self.s.correct(dict(key='r1|1', grams=33)); self.s.sync([self.run_(grams=50)], []); self.assertEqual(self.s.remaining(a), 967)

    def test_aviso_de_poco_una_vez(self):
        a = self.bobina(initial=110); self.s.load(dict(printer='u1', slot=1, spool=a), P)
        self.assertEqual(len(self.s.sync([self.run_(grams=20)], [])), 1); self.assertEqual(self.s.sync([self.run_(grams=25)], []), [])

    def test_antes_de_imprimir(self):
        a = self.bobina(initial=30); self.s.load(dict(printer='u1', slot=2, spool=a), P); r = self.s.check('u1', dict(stats=dict(filamentG=[5, 40])))['rows']
        self.assertEqual([(v['slot'], v['enough']) for v in r], [(2, False)])

    def test_archivo_danado_no_se_pierde(self):
        self.path.write_text('{roto'); bobinas.Store(self.path); self.assertTrue(list(Path(self.d.name).glob('*.danado-*')))

    def test_datos_malos(self):
        for bad in (dict(material=''), dict(color='rojo'), dict(initial=-3), dict(price='x')):
            with self.assertRaises(ValueError):
                self.bobina(**bad)
        with self.assertRaises(ValueError):
            self.s.load(dict(printer='nadie', slot=1, spool=None), P)

    def test_plegado_conserva_la_cuenta(self):
        a = self.bobina(); self.s.load(dict(printer='u1', slot=1, spool=a), P); self.s.sync([self.run_('r%d' % i, 1.) for i in range(50)], []); left = self.s.remaining(a); self.s._fold(); self.assertEqual(self.s.remaining(a), left)


class Consumo(unittest.TestCase):
    def test_terminada_usa_el_laminado(self):
        r = dict(name='Imaquina_abcdefabcdef.3mf', status='completed', partial=True, slots=[dict(slot=1, grams=3)]); self.assertEqual(bobinas.usage(r, [dict(id='abcdefabcdef99', stats=dict(filamentG=[0, 12.5]))]), {2: (12.5, False)})

    def test_detenida_es_proporcional_y_estimada(self):
        r = dict(name='x', status='unknown', progress=25, partial=True, planned=[dict(slot=3, grams=80)], slots=[]); self.assertEqual(bobinas.usage(r), {3: (20, True)})

    def test_u1_por_cabezal(self):
        r = dict(name='x', status='completed', counterObserved=True, partial=False, planned=[dict(tool=0, grams=None)], slots=[], heads={'0': dict(meters=10), '2': dict(meters=0)})
        u = bobinas.usage(r); self.assertEqual(list(u), [1]); self.assertAlmostEqual(u[1][0], 29.8, 1)

    def test_sin_datos_no_inventa(self):
        self.assertEqual(bobinas.usage(dict(name='x', status='printing', slots=[])), {})


class Estados(unittest.TestCase):
    def seq(self, *rows):
        w = avisos.Watcher(); return [w.status('p', dict(dict(ok=True, filename='a.3mf'), **r)) for r in rows]

    def test_cambios(self):
        k = lambda *s: [v and v[0] for v in self.seq(*[dict(status=x, progress=50) for x in s])]
        self.assertEqual(k('printing', 'printing', 'completed', 'idle'), [None, None, 'fin', None])
        self.assertEqual(k('idle', 'heating', 'printing'), [None, None, 'inicio'][:2] + [None])
        self.assertEqual(k('idle', 'printing', 'paused', 'printing'), [None, 'inicio', 'pausa', None])
        self.assertEqual(k('printing', 'error', 'error'), [None, 'error', None])
        self.assertEqual(k('printing', 'idle'), [None, 'error'])

    def test_desconexion_no_avisa(self):
        self.assertEqual(self.seq(dict(status='printing'), dict(ok=False, status=None), dict(status='unknown'), dict(status='printing')), [None] * 4)

    def test_fin_sin_estado_final(self):
        self.assertEqual(self.seq(dict(status='printing', progress=99), dict(status='idle'))[1][0], 'fin')


class Celular(unittest.TestCase):
    def test_cifrado_rfc8291(self):
        # Vector oficial del apéndice A del RFC 8291.
        from cryptography.hazmat.primitives.asymmetric import ec
        sender = avisos._private('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw')
        out = avisos.encrypt(b'When I grow up, I want to be a watermelon', avisos.un64('BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4'), avisos.un64('BTBZMqHH6r4Tts7J_aSIgg'), sender, avisos.un64('DGv6ra1nlYgDCS1FRnbzlw'))
        self.assertEqual(avisos.b64(out), 'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN')

    def codigo(self, e='https://fcm.googleapis.com/fcm/send/abc'):
        key = avisos.vapid_keys(); return avisos.b64(json.dumps(dict(e=e, p=avisos.b64(avisos.public_point(avisos._private(key))), a=avisos.b64(os.urandom(16)), n='Mi celular')).encode())

    def test_codigo_del_celular(self):
        self.assertEqual(avisos.subscription(self.codigo())['name'], 'Mi celular')
        for bad in ('https://malo.example/x', 'http://fcm.googleapis.com/x', 'https://fcm.googleapis.com.malo.com/x', 'https://u@fcm.googleapis.com/x', 'https://127.0.0.1/x', 'https://fcm.googleapis.com:8443/x'):
            with self.assertRaises(ValueError):
                avisos.subscription(self.codigo(bad))
        with self.assertRaises(ValueError):
            avisos.subscription('basura')

    def test_firma(self):
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        k = avisos.vapid_keys(); t = avisos.vapid_header(k, 'https://web.push.apple.com/q').split('t=')[1].split(',')[0]; h, c, s = t.split('.'); s = avisos.un64(s)
        avisos._private(k).public_key().verify(encode_dss_signature(int.from_bytes(s[:32], 'big'), int.from_bytes(s[32:], 'big')), (h + '.' + c).encode(), ec.ECDSA(hashes.SHA256())); self.assertEqual(json.loads(avisos.un64(c))['aud'], 'https://web.push.apple.com')

    def test_secretos_guardados_y_ocultos(self):
        with tempfile.TemporaryDirectory() as d:
            c = avisos.Config(d); c.secret.update(bot='123456:' + 'A' * 35, chat='9'); c.save()
            self.assertNotIn(b'AAAA', (Path(d) / 'avisos.dpapi').read_bytes()); self.assertNotIn('AAAA', (Path(d) / 'avisos.json').read_text()); self.assertNotIn('AAAA', json.dumps(c.public()))
            self.assertEqual(avisos.Config(d).secret['chat'], '9')

    def test_telegram_solo_con_el_codigo(self):
        with tempfile.TemporaryDirectory() as d:
            avisos.CONFIG = c = avisos.Config(d, lambda raw, back=False: raw); b = mock.Mock(); b.DATA = Path(d); sent = []
            def falso(token, method, fields=None, photo=None):
                sent.append(method); return dict(username='mi_bot') if method == 'getMe' else ups if method == 'getUpdates' else {}
            with mock.patch.object(avisos, 'telegram', falso):
                avisos.action(b, dict(action='telegram', token='x')); code = avisos.PAIR['code']
                ups = [dict(message=dict(text='/start otro', chat=dict(id=5, type='private'))), dict(message=dict(text='/start ' + code, chat=dict(id=6, type='group')))]
                self.assertFalse(avisos.action(b, dict(action='telegram-check'))['telegram']['connected'])
                ups.append(dict(message=dict(text='/start ' + code, chat=dict(id=7, type='private')))); avisos.action(b, dict(action='telegram-check'))
                self.assertEqual(c.secret['chat'], '7')
                self.assertEqual(avisos.deliver(c, dict(name='U1', text='Terminó', photo=b'\xff\xd8')), 1); self.assertEqual(sent[-1], 'sendPhoto')
            avisos.CONFIG = None

    def test_sin_configurar_no_sale_nada(self):
        with mock.patch.object(avisos, 'request', side_effect=AssertionError('salió a Internet')):
            avisos.CONFIG = None; avisos.emit(None, P[0], 'fin', 'Terminó'); self.assertEqual(avisos.recent(0)['rows'][-1]['text'], 'Terminó')


if __name__ == '__main__':
    unittest.main()
