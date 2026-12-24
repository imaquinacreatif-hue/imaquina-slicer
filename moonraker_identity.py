"""065: completa el modelo de una impresora Moonraker que no lo declara en /printer/info.

Muchas impresoras Klipper (por ejemplo la Snapmaker U1) dejan vacío el campo `model` de
`/printer/info`, pero sí publican su nombre de equipo en `/machine/system_info`
(`result.system_info.product_info.device_name`). Sin modelo, el alta las guardaba como
genéricas: sin catálogo, 1 slot y sin cámara. Con el modelo, el alta ya resuelve el catálogo,
los slots y la cámara igual que si se hubiera elegido a mano.

Vale para TODAS las marcas e impresoras Moonraker, actuales y futuras: solo lee un dato que la
propia máquina publica y rellena el modelo cuando falta. No modifica monitor_core: envuelve
`network_discovery.identify_http` (inyección en el arranque, como el resto de mejoras).
Solo peticiones GET de lectura, con tiempo de espera breve.
"""
import http.client
import json
import logging

import network_discovery as nd

_FIELDS = ('device_name', 'model', 'machine_name', 'name')


def _device_name(ip, port, key=''):
    """Nombre de equipo que la máquina publica en /machine/system_info, o '' si no se puede leer."""
    try:
        conn = http.client.HTTPConnection(ip, port, timeout=0.6)
        try:
            conn.request('GET', '/machine/system_info', headers={'X-Api-Key': key} if key else {})
            response = conn.getresponse()
            data = response.read(262145)
            if response.status != 200 or len(data) > 262144:
                return ''
            info = json.loads(data)
        finally:
            conn.close()
    except (OSError, ValueError, http.client.HTTPException):
        return ''
    product = info.get('result', {}).get('system_info', {}).get('product_info', {}) if isinstance(info, dict) else {}
    if not isinstance(product, dict):
        return ''
    for field in _FIELDS:
        value = product.get(field)
        if isinstance(value, str) and value.strip() and value.strip().isprintable():
            return value.strip()[:160]
    return ''


def enrich(result, ip, port, key=''):
    """Si es Moonraker y no trae modelo, lo completa desde /machine/system_info."""
    if not isinstance(result, dict) or result.get('protocol') != 'moonraker':
        return result
    if nd.clean(result.get('model')):
        return result
    name = _device_name(ip, port, key)
    if not name:
        return result
    profile = nd.profile_for('moonraker', name, 'Snapmaker ' + name)
    if profile:
        result['model'] = profile['model']
        result['catalogId'] = profile['id']
        result['brand'] = profile['brand']
        result['name'] = result.get('name') or (profile['brand'] + ' ' + profile['model'])
        if profile.get('slots'):
            result['slotCount'] = profile['slots']
    else:
        # Al menos deja de estar vacío: el alta conserva lo que la máquina dice de sí misma.
        result['model'] = name
    return result


def install():
    """Envuelve network_discovery.identify_http para rellenar el modelo que falta."""
    if getattr(nd, '_imaquina_model_enriched', False):
        return
    original = nd.identify_http

    def identify_http(ip, port, key=''):
        try:
            return enrich(original(ip, port, key), ip, port, key)
        except Exception:
            logging.info('No se pudo completar el modelo de la impresora Moonraker', exc_info=True)
            return original(ip, port, key)

    identify_http.__wrapped__ = original
    nd.identify_http = identify_http
    nd._imaquina_model_enriched = True
