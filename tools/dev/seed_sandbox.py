"""Registra impresoras de PRUEBA en la base del sandbox (nunca en datos reales).

Usa IPs del rango de documentación 192.0.2.0/24 (RFC 5737), no enrutable: ninguna
orden puede llegar a una máquina física. Una por cada familia/conector actual.
"""
import json, sqlite3, sys
from pathlib import Path

DB = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / 'sandbox' / 'datos' / 'taller.sqlite3')
if 'sandbox' not in str(DB).lower():
    raise SystemExit('Solo se permite sembrar una base dentro de sandbox')

def printer(pid, name, brand, model, protocol, ip, port, slots):
    return dict(id=pid, name=name, brand=brand, model=model, protocol=protocol, ip=ip, port=port, serial='', code='',
                apiKey='', camera='', catalogId='', cameraEnabled=False, visionEnabled=False, slotCount=slots,
                refreshSeconds=3, visualMode='auto', autoPort=protocol == 'moonraker', test=True)

PRINTERS = [
    printer('printer-test-u1', 'PRUEBA Snapmaker U1', 'Snapmaker', 'U1', 'moonraker', '192.0.2.11', 7125, 4),
    printer('printer-test-ad5x', 'PRUEBA Flashforge AD5X', 'Flashforge', 'AD5X', 'flashforge', '192.0.2.12', 8898, 4),
    printer('printer-test-c5p', 'PRUEBA Creator 5 Pro original', 'Flashforge', 'Creator 5 Pro', 'flashforge', '192.0.2.13', 8898, 4),
    printer('printer-test-c5p-oc', 'PRUEBA Creator 5 Pro OpenCreator', 'Flashforge', 'Creator 5 Pro', 'moonraker', '192.0.2.14', 7125, 4),
    printer('printer-test-ke', 'PRUEBA Ender-3 V3 KE', 'Creality', 'Ender-3 V3 KE', 'creality', '192.0.2.15', 9999, 1),
]

with sqlite3.connect(DB) as c:
    c.execute('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL)')
    for p in PRINTERS:
        c.execute('INSERT INTO records(id,kind,data) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                  (p['id'], 'printer', json.dumps(p)))
print('impresoras de prueba:', [p['id'] for p in PRINTERS])
