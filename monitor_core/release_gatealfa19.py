"""Only connection recovery, discovery reuse and build identity may differ."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
ALLOWED={'network_recovery.py','printer_discovery.py','release_info.py','panel.html','protocol_reference/panel.html','FUNCIONES_APROBADAS_BASE_28.json','fleet_protocol_manifest.json'}
NEW=set()
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_18.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_19.json').read_text())
 changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h};assert changed==ALLOWED=={v['path'] for v in auth['changes']},changed
 for v in auth['changes']:assert v['before']==base[v['path']] and v['after']==sha(ROOT/v['path']),v['path']
 assert NEW=={v['path'] for v in auth['newModules']}
 for v in auth['newModules']:assert sha(ROOT/v['path'])==v['sha256']
 for p in (ROOT/'historical_alfa18').iterdir():assert sha(p)==base[p.name],p.name
 old=json.loads((ROOT/'historical_alfa18/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','bridgeFunctions','detectorProtectedMethods','functionFingerprintAlgorithm']:assert old[section]==current[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 for n in ['models.js','surface_path_cache.js','gcode_timing.js','parse_worker.js','packed_model.js','snapmaker_u1_live.js','u1_motion_smoothing.js','panel.js','motion_live.js','machine_scenes.js','camera.py','vision.py','alerts.py','native_detector.py','moonraker_motion.py','surface_raster.js','surface_raster_worker.js']:assert sha(ROOT/n)==base[n],n
 assert sha(ROOT/'bridge.py')==base['bridge.py'] and sha(ROOT/'ImaquinaPrint.spec')==base['ImaquinaPrint.spec']
 html=(ROOT/'panel.html').read_text().replace('0.1.0-alpha.19','0.1.0-alpha.18');assert html==(ROOT/'historical_alfa18/panel.html').read_text()
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256'],d['path']
 return dict(passed=True,base='0.1.0-alpha.18',changed=sorted(changed),newModules=sorted(NEW),originalOfflineComponentsVerified=67,approvedParserGeometryClockHeadBedAssetsControlsAICameraFilesExact=True,historicalFilesTestsExact=True,windowsFreezeRootCauseVerified=False,physicalVerified=False,windowsVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
