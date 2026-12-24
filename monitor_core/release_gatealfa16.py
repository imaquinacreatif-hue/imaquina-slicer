"""Exact published-alpha13 gate; only U1 presentation and asset wiring may differ."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ALLOWED={'moonraker_motion.py',  'version_badge.js', 'fan_controls.js', 'u1_motion_smoothing.js', 'ImaquinaPrint.spec', 'protocol_reference/fan_controls.js', 'motion_live.js', 'protocol_reference/u1_motion_smoothing.js', 'snapmaker_u1_live.js', 'machine_scenes.js', 'FUNCIONES_APROBADAS_BASE_28.json', 'protocol_reference/motion_live.js', 'panel.html', 'fleet_protocol_manifest.json', 'bridge.py', 'release_info.py', 'protocol_reference/snapmaker_u1_live.js', 'protocol_reference/panel.html', 'panel.js', 'protocol_reference/machine_scenes.js', 'protocol_reference/panel.js'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_15.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_16.json').read_text())
 changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
 assert changed==ALLOWED=={v['path'] for v in auth['changes']},(changed-ALLOWED,ALLOWED-changed)
 for v in auth['changes']:assert v['before']==base[v['path']] and v['after']==sha(ROOT/v['path']),v['path']
 for p in (ROOT/'historical_alfa15').iterdir():assert sha(p)==base[p.name],p.name
 old=json.loads((ROOT/'historical_alfa15/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','bridgeFunctions','detectorProtectedMethods','functionFingerprintAlgorithm']:assert old[section]==current[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 bridge=(ROOT/'bridge.py').read_text().replace("'/u1_file_materials.js':'u1_file_materials.js',",'')
 bridge=bridge.replace("  if u.path=='/api/u1-file-materials':\n   self.send_json(__import__('u1_file_materials').read(__import__(__name__),q.get('id',[''])[0],q.get('version',[''])[0]));return\n",'')
 assert bridge==(ROOT/'historical_alfa15/bridge.py').read_text(),'only readonly metadata/static GETs authorized'
 for name in ['models.js','gcode_timing.js','parse_worker.js','vision.py','native_detector.py','camera.py','alerts.py','moonraker_transport.py']:assert sha(ROOT/name)==base[name],name
 bundle=(ROOT/'snapmaker_u1_live.js').read_text();assert (ROOT/'u1_motion_smoothing.js').read_text() in bundle and (ROOT/'u1_file_materials.js').read_text() in bundle
 assert '/u1_motion_smoothing.js' not in (ROOT/'panel.html').read_text(),'no independent presentation load'

 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 for n,h in assets.items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256'],d['path']
 return dict(passed=True,base='0.1.0-alpha.15',changed=sorted(changed),originalOfflineComponentsVerified=67,approvedCoreParserGeometryClocksControlsAICameraImagesExact=True,historicalFilesTestsExact=True,nativeSubscribeObjectsExact=True,u1PresentationAndClockAdapterChanged=True,physicalVerified=False,windowsVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
