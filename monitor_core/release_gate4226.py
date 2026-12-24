"""Native notices only; approved simulation and control paths exact4225."""
from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','creator_support.py','moonraker_transport.py','translations.json','protocol_reference/translations.json','release_info.py','setup_windows.ps1','setup_worker.ps1','offline_manifest.json','fleet_protocol_manifest.json'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_25_TEST.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 import verify_baseline;verify_baseline.verify()
 import fleet_protocol;assert fleet_protocol.integrity(ROOT)['ok']
 fm=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in fm['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n)
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67 and deps==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 for image in json.loads((ROOT/'assets/printers/approved-machine-scenes-4223.json').read_text())['assets']:assert sha(ROOT/image['path'])==image['sha256']
 for n in ['bridge.py','creator_ui.js','version_badge.js','machine_scenes.js','gcode_file_colors.js','gcode_file_colors.py','models.js','panel.js','parse_worker.js','packed_model.js','pipeline.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','vision.py','camera.py','printer-catalog.json','fleet_sacp.py']:assert sha(ROOT/n)==base[n]
 assert all(sha(ROOT/n)==h for n,h in base.items() if n.startswith('tests/'))
 with zipfile.ZipFile(ROOT.parent/'delivery4225/Imaquina_Print_4_2_25_Test_Codigo_y_Pruebas.zip') as z:
  old=json.loads(z.read('Imaquina_Print_4_2_25_Test/translations.json'));transport=z.read('Imaquina_Print_4_2_25_Test/moonraker_transport.py').decode()
 assert (ROOT/'moonraker_transport.py').read_text()==transport.replace("('print_stats','virtual_sdcard','display_status','toolhead'","('print_stats','virtual_sdcard','display_status','webhooks','pause_resume','toolhead'")
 now=json.loads((ROOT/'translations.json').read_text());assert all(now[k]==v for k,v in old.items()) and len(set(now)-set(old))==1
 return dict(passed=True,base='4.2.25-test',changed=changed,offlineComponentsVerified=67,approvedSimulationColoursBedAndArtExact=True,bridgeClocksControlsCameraAndAIExact=True,moonrakerChangeOnlyTwoDeclaredReadObjects=True,historicalTestsPreserved=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
