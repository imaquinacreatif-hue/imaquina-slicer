"""Narrow scope against the exact published alpha11, retaining historical evidence."""
from pathlib import Path
import ast,hashlib,json
ROOT=Path(__file__).resolve().parent
ALLOWED={'FUNCIONES_APROBADAS_BASE_28.json','ImaquinaPrint.spec','bridge.py','connection_setup.py','fleet_discovery.py','fleet_network_ui.js','fleet_protocol_manifest.json','local_network.py','network_discovery.py','panel.js','printer_discovery.js','printer_discovery.py','protocol_reference/fleet_network_ui.js','protocol_reference/panel.js','protocol_reference/responsive_runtime.js','release_info.py','responsive_runtime.js'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_11.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_12.json').read_text());changes={r['path']:r for r in auth['changes']}
 changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
 assert changed==ALLOWED==set(changes),(changed-ALLOWED,ALLOWED-changed)
 for n in changed:assert changes[n]['before']==base[n] and changes[n]['after']==sha(ROOT/n),n
 # Every historical test, asset, model engine, native connector, clock, detector,
 # setup and calibration outside this explicit set remains exact alpha11.
 for n in base:
  if n.startswith(('tests/','assets/')) or n not in ALLOWED:assert sha(ROOT/n)==base[n],n
 for n in ['FUNCIONES_APROBADAS_BASE_28.json','fleet_protocol_manifest.json']:assert sha(ROOT/'historical_alfa11'/n)==base[n]
 old=json.loads((ROOT/'historical_alfa11/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','detectorProtectedMethods','functionFingerprintAlgorithm']:
  assert current[section]==old[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 for n,h in old['bridgeFunctions'].items():
  if n!='ff_read':assert current['bridgeFunctions'][n]==h,n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 # Exact one-condition offscreen delta. Every other panel function stays exact.
 panel=(ROOT/'panel.js').read_text().replace("if(!(task.model?.commandTiming||task.model?.scene?.creator)||task.demoStarted","if(!task.model?.scene?.creator||task.demoStarted")
 assert hashlib.sha256(panel.encode()).hexdigest()==base['panel.js']
 # ff_read changed only response-error classification, never acquisition/control.
 bridge=(ROOT/'bridge.py').read_text().replace("   raise ValueError(__import__('network_access').flashforge_response(raw_payload))", "   message=str(raw_payload.get('message') or raw_payload.get('msg') or '').lower()\n   if 'sn is different' in message:raise ValueError('La serie guardada no coincide con la impresora que responde en esta IP; se intentará recuperar su dirección sin borrar el registro.')\n   raise ValueError('La impresora rechazó el acceso LAN; se conserva el registro. Revisa su código de acceso en Inicio → Conexión.')")
 assert hashlib.sha256(bridge.encode()).hexdigest()==base['bridge.py']
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 for n,h in assets.items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'],item['path']
 return dict(passed=True,base='0.1.0-alpha.11',changed=sorted(changed),historicalTestsAndManifestsPreserved=True,parserGeometryClockMathControlsAICameraAssetsExact=True,offlineComponents=67,physicalVerified=False,windowsVerified=False,bothModesEveryModelVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
