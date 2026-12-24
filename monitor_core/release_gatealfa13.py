"""Narrow delta against published alpha12, including exact native controls/engines/history."""
import ast,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ALLOWED={'FUNCIONES_APROBADAS_BASE_28.json','ImaquinaPrint.spec','bridge.py','connection_setup.py','fan_control.py','fleet_protocol_manifest.json','network_access.py','panel.html','printer_discovery.js','printer_discovery.py','protocol_reference/panel.html','release_info.py','temperature_control.py'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_12.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_13.json').read_text());changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
 assert changed==ALLOWED=={v['path'] for v in auth['changes']},(changed-ALLOWED,ALLOWED-changed)
 for v in auth['changes']:assert v['before']==base[v['path']] and v['after']==sha(ROOT/v['path']),v['path']
 for name in base:
  if name not in ALLOWED:assert sha(ROOT/name)==base[name],name
 for p in (ROOT/'historical_alfa12').glob('*'):assert sha(p)==base[p.name],p.name
 old=json.loads((ROOT/'historical_alfa12/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','detectorProtectedMethods','functionFingerprintAlgorithm']:assert old[section]==current[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 old_nodes={n.name:n for n in ast.parse((ROOT/'historical_alfa12/bridge.py').read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))};new_nodes={n.name:n for n in ast.parse((ROOT/'bridge.py').read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
 for name in old_nodes:
  if name not in ('ff_client','ff_read','read_one'):assert verify_baseline.function_digest(old_nodes[name])==verify_baseline.function_digest(new_nodes[name]),name
 # Normalize only the single acquisition statement; all approved FF interpretation stays exact.
 new=(ROOT/'bridge.py').read_text();a="  if __import__('flashforge_cloud').active(p):raw_payload=await asyncio.to_thread(__import__('flashforge_cloud').detail,__import__(__name__),p)\n  else:raw_payload=";new=new.replace(a,'  raw_payload=')
 node=next(n for n in ast.parse(new).body if isinstance(n,ast.AsyncFunctionDef) and n.name=='ff_read');assert verify_baseline.function_digest(node)==verify_baseline.function_digest(old_nodes['ff_read'])
 for name in ['fan_control.py','temperature_control.py']:
  field='fans' if name=='fan_control.py' else 'heaters';s=(ROOT/name).read_text().replace(" if r.get('connectionRoute')=='flashforge-owner-cloud':return dict(signature=signature(p),"+field+"=[],connectionLimit='Canal no implementado por nube; acceso local aprobado conservado.')\n",'');assert s==(ROOT/'historical_alfa12'/name).read_text()
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 for name,h in assets.items():assert sha(ROOT/name)==h==sha(ROOT/'protocol_reference'/name),name
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'],item['path']
 return dict(passed=True,base='0.1.0-alpha.12',changed=sorted(changed),parserGeometryClocksControlsAIImagesCameraExact=True,historicalFilesAndTestsExact=True,offlineOriginalComponentsVerified=67,vendorSDKRedistributed=False,realCloudServiceVerified=False,windowsVerified=False,physicalVerified=False,universalBothModesCertified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
