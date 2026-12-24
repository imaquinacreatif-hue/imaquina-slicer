"""Narrow PNG-delivery/version-label repair against the published4223 source."""
from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','bridge.py','version_badge.js','protocol_reference/version_badge.js','release_info.py','setup_windows.ps1','setup_worker.ps1','offline_manifest.json','fleet_protocol_manifest.json'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_23_TEST.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parents[1]/'recovered/Imaquina_Print_4_2_23_Test_Codigo_y_Pruebas.zip') as z:
  old=z.read('Imaquina_Print_4_2_23_Test/bridge.py').decode();assert (ROOT/'bridge.py').read_text()==old.replace("'webp':'image/webp'}[fn.split('.')[-1]]","'webp':'image/webp','png':'image/png'}[fn.split('.')[-1]]")
 import verify_baseline;verify_baseline.verify()
 import fleet_protocol;assert fleet_protocol.integrity(ROOT)['ok']
 fm=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in fm['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n)
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67 and deps==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 for image in json.loads((ROOT/'assets/printers/approved-machine-scenes-4223.json').read_text())['assets']:assert sha(ROOT/image['path'])==image['sha256']
 for n in ['machine_scenes.js','gcode_file_colors.js','gcode_file_colors.py','models.js','panel.js','parse_worker.js','packed_model.js','pipeline.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','vision.py','camera.py']:assert sha(ROOT/n)==base[n]
 assert all(sha(ROOT/n)==h for n,h in base.items() if n.startswith('tests/'))
 return dict(passed=True,base='4.2.23-test',changed=changed,offlineComponentsVerified=67,approvedArtAndRenderersExact=True,originalParserClocksControlsCameraAndAIExact=True,historicalTestsPreserved=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
