"""065: completar el modelo de una impresora Moonraker que no lo declara (p. ej. Snapmaker U1).

La U1 deja vacío el `model` de /printer/info pero publica su nombre de equipo en
/machine/system_info (product_info.device_name = 'U1'); sin modelo se guardaba como genérica
(sin catálogo, 1 slot, sin cámara). El módulo lo completa y el alta resuelve el resto.
"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (BASE, os.path.join(BASE, 'monitor_core')):
    if path not in sys.path:
        sys.path.insert(0, path)

import network_discovery as nd  # noqa: E402
import moonraker_identity as mi  # noqa: E402


class CatalogoU1(unittest.TestCase):
    def test_el_catalogo_tiene_la_u1_como_moonraker_con_4_slots(self):
        profile = nd.profile_for('moonraker', 'U1', 'Snapmaker U1')
        self.assertIsNotNone(profile)
        self.assertEqual(profile['id'], 'snapmaker-u1')
        self.assertEqual(profile['brand'], 'Snapmaker')
        self.assertEqual(profile['model'], 'U1')
        self.assertEqual(profile.get('slots'), 4)


class Enriquecer(unittest.TestCase):
    def setUp(self):
        self._orig = mi._device_name

    def tearDown(self):
        mi._device_name = self._orig

    def _con_device_name(self, name):
        mi._device_name = lambda ip, port, key='': name

    def test_u1_sin_modelo_queda_reconocida(self):
        self._con_device_name('U1')
        base = dict(protocol='moonraker', name='lava', model='', physicalHeadCount=4)
        out = mi.enrich(dict(base), '10.0.0.5', 7125)
        self.assertEqual(out['model'], 'U1')
        self.assertEqual(out['catalogId'], 'snapmaker-u1')
        self.assertEqual(out['brand'], 'Snapmaker')
        self.assertEqual(out['slotCount'], 4)
        self.assertEqual(out['name'], 'lava')  # conserva el nombre elegido por la persona

    def test_no_toca_una_moonraker_que_ya_trae_modelo(self):
        self._con_device_name('U1')
        base = dict(protocol='moonraker', name='Neptune', model='Neptune 4', catalogId='elegoo-neptune-4')
        out = mi.enrich(dict(base), '10.0.0.6', 7125)
        self.assertEqual(out['model'], 'Neptune 4')
        self.assertEqual(out['catalogId'], 'elegoo-neptune-4')

    def test_moonraker_desconocida_al_menos_deja_de_estar_vacia(self):
        # Vale para todas las marcas: si la máquina publica un nombre, se conserva aunque
        # no esté en el catálogo (así el alta no la guarda sin modelo).
        self._con_device_name('MiKlipperRara')
        out = mi.enrich(dict(protocol='moonraker', name='host', model=''), '10.0.0.7', 7125)
        self.assertEqual(out['model'], 'MiKlipperRara')
        self.assertNotIn('catalogId', out)

    def test_sin_device_name_no_cambia_nada(self):
        self._con_device_name('')
        out = mi.enrich(dict(protocol='moonraker', name='host', model=''), '10.0.0.8', 7125)
        self.assertEqual(out['model'], '')
        self.assertNotIn('catalogId', out)

    def test_no_toca_otros_protocolos(self):
        self._con_device_name('U1')
        out = mi.enrich(dict(protocol='flashforge', model=''), '10.0.0.9', 8898)
        self.assertEqual(out['model'], '')


class Instalar(unittest.TestCase):
    def tearDown(self):
        # restaurar identify_http original para no afectar a otras pruebas
        orig = getattr(nd.identify_http, '__wrapped__', None)
        if orig is not None:
            nd.identify_http = orig
        nd._imaquina_model_enriched = False

    def test_envuelve_identify_http_y_es_idempotente(self):
        nd._imaquina_model_enriched = False
        original = nd.identify_http
        mi.install()
        self.assertIsNot(nd.identify_http, original)
        self.assertIs(nd.identify_http.__wrapped__, original)
        envuelto = nd.identify_http
        mi.install()  # segunda vez: no debe re-envolver
        self.assertIs(nd.identify_http, envuelto)


if __name__ == '__main__':
    unittest.main()
