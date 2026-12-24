"""V.Alfa: preserve approved C5P kernels, assets, controls and historical evidence."""
from pathlib import Path
import ast,hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','bridge.py','fleet_protocol.py','creator_support.py','panel.html','protocol_reference/panel.html','ImaquinaPrint.spec','installer.py','release_info.py','version_badge.js','setup_windows.ps1','setup_worker.ps1','offline_manifest.json','fleet_protocol_manifest.json','translations.json','protocol_reference/translations.json'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_26_TEST.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 import verify_baseline;verify_baseline.verify()
 import fleet_protocol;assert fleet_protocol.integrity(ROOT)['ok']
 fm=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in fm['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n)
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67 and deps==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 # Approved parser, motion, file colours, C5P graphics, camera, IA and controls exact.
 for n in ['models.js','panel.js','parse_worker.js','packed_model.js','pipeline.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','parsed_cache420.js','machine_scenes.js','gcode_file_colors.js','gcode_file_colors.py','creator_ui.js','creator_live.js','creator_inspection.js','vision.py','camera.py','temperature_control.py','fan_control.py','creality_temperature.py','creality_monitor.py','moonraker_transport.py','fleet_runtime.py','fleet_creality.py','printer-catalog.json']:assert sha(ROOT/n)==base[n],n
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 with zipfile.ZipFile(ROOT.parent/'delivery4226/Imaquina_Print_4_2_26_Test_Codigo_y_Pruebas.zip') as z:
  original=ast.parse(z.read('Imaquina_Print_4_2_26_Test/bridge.py').decode());current=ast.parse((ROOT/'bridge.py').read_text())
  old={n.name:n for n in original.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))};new={n.name:n for n in current.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
  diffs=[n for n in old if ast.dump(old[n])!=ast.dump(new[n])];assert set(diffs)=={'state_payload','creality_sync'},diffs
  translations=json.loads(z.read('Imaquina_Print_4_2_26_Test/translations.json'))
 current=json.loads((ROOT/'translations.json').read_text());assert all(current[k]==v for k,v in translations.items())
 profiles=json.loads((ROOT/'machine_profiles.json').read_text())['profiles'];catalog=json.loads((ROOT/'printer-catalog.json').read_text());assert set(profiles)=={p['id'] for p in catalog}
 for p in profiles.values():
  if p.get('scene'):assert sha(ROOT/p['scene']['image'].lstrip('/'))==p['scene']['imageSha256']
 return dict(passed=True,base='4.2.26-test',changed=changed,approvedC5PKernelsAssetsControlsExact=True,AD5XApprovedRendererExact=True,protectedBridgeFunctionsPreservedExceptAuthorized=['state_payload','creality_sync'],historicalTestsAndArtPreserved=True,offlineComponentsVerified=67,catalogProfiles=len(profiles))
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
