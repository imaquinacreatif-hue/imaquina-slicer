"""Exact published-alpha13 gate; only U1 presentation and asset wiring may differ."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ALLOWED={'protocol_reference/motion_live.js', 'snapmaker_u1_live.js', 'protocol_reference/machine_scenes.js', 'machine_scenes.js', 'FUNCIONES_APROBADAS_BASE_28.json', 'fleet_protocol_manifest.json', 'release_info.py', 'protocol_reference/u1_motion_smoothing.js', 'motion_live.js', 'u1_motion_smoothing.js', 'protocol_reference/snapmaker_u1_live.js'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_14.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_15.json').read_text())
 changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
 assert changed==ALLOWED=={v['path'] for v in auth['changes']},(changed-ALLOWED,ALLOWED-changed)
 for v in auth['changes']:assert v['before']==base[v['path']] and v['after']==sha(ROOT/v['path']),v['path']
 for p in (ROOT/'historical_alfa14').iterdir():assert sha(p)==base[p.name],p.name
 old=json.loads((ROOT/'historical_alfa14/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','bridgeFunctions','detectorProtectedMethods','functionFingerprintAlgorithm']:assert old[section]==current[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 assert sha(ROOT/'bridge.py')==base['bridge.py']
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 for n,h in assets.items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256'],d['path']
 return dict(passed=True,base='0.1.0-alpha.14',changed=sorted(changed),originalOfflineComponentsVerified=67,approvedCoreParserGeometryClocksControlsAICameraImagesExact=True,historicalFilesTestsExact=True,nativeBackendTransportExact=True,u1PresentationAndClockAdapterChanged=True,physicalVerified=False,windowsVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
