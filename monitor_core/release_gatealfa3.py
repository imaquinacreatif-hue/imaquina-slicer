"""Authorized Alpha3 deltas, checked against exact published Alpha2 bytes."""
from pathlib import Path
import json,hashlib,zipfile,ast
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','ImaquinaPrint.spec','release_info.py','fleet_protocol_manifest.json','ad5x_material_recovery.js','protocol_reference/ad5x_material_recovery.js','creator_support.py'}
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_2.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 import verify_baseline,fleet_protocol;verify_baseline.verify();assert fleet_protocol.integrity(ROOT)['ok']
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa2/Imaquina_Print_V_Alfa_2_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_2/'+n).decode()
  prior=ast.parse(old('creator_support.py'));new=ast.parse((ROOT/'creator_support.py').read_text());functions=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))};a=functions(prior);b=functions(new);assert [n for n in a if a[n]!=b[n]]==['progress_notice']
  addition=' from material_activity import notice\n activity=notice(p,detail)\n if activity:return activity\n';assert (ROOT/'creator_support.py').read_text().replace(addition,'')==old('creator_support.py')
  assert (ROOT/'ImaquinaPrint.spec').read_text().replace("'material_activity',",'')==old('ImaquinaPrint.spec')
  assert (ROOT/'release_info.py').read_text().replace('0.1.0-alpha.3','0.1.0-alpha.2').replace('2026-11-21-alfa3','2026-11-20-alfa2')==old('release_info.py')
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['models.js','panel.js','gcode_timing.js','layer_playback_clock.js','machine_scenes.js','cartesian_scene_alfa.js','gcode_file_colors.js','machine_screen.js','bridge.py','vision.py','native_detector.py','camera.py','moonraker_transport.py','ff_materials.py','machine_registry.py','machine_profiles.json','panel.html']:assert sha(ROOT/n)==base[n],n
 fm=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in fm['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n)
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for item in deps:assert sha(ROOT/item['path'])==item['sha256']
 return dict(passed=True,base='V.Alfa alpha.2',changed=changed,approvedCoreModulesExact=True,C5PProtected=True,sideActivityWindowDeferred=True,historicalTestsAndArtExact=True,offlineComponents=67,fullUserGcodeAvailable=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
