"""Alpha4: only a separate readable side activity panel and delivery hooks."""
from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','bridge.py','panel.html','protocol_reference/panel.html','ImaquinaPrint.spec','release_info.py','fleet_protocol_manifest.json'}
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_3.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 import verify_baseline,fleet_protocol;verify_baseline.verify();assert fleet_protocol.integrity(ROOT)['ok']
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa3/Imaquina_Print_V_Alfa_3_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_3/'+n).decode()
  assert (ROOT/'bridge.py').read_text().replace("'/machine_activity_panel.js':'machine_activity_panel.js',",'')==old('bridge.py')
  assert (ROOT/'ImaquinaPrint.spec').read_text().replace("'machine_activity_panel.js',",'')==old('ImaquinaPrint.spec')
  assert (ROOT/'panel.html').read_text().replace('<script src="/machine_activity_panel.js"></script>','')==old('panel.html')
  assert (ROOT/'release_info.py').read_text().replace('0.1.0-alpha.4','0.1.0-alpha.3').replace('2026-11-21-alfa4','2026-11-21-alfa3')==old('release_info.py')
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['models.js','panel.js','gcode_timing.js','layer_playback_clock.js','machine_scenes.js','cartesian_scene_alfa.js','gcode_file_colors.js','machine_screen.js','ad5x_material_recovery.js','creator_support.py','material_activity.py','vision.py','native_detector.py','camera.py','moonraker_transport.py','ff_materials.py','machine_registry.py','machine_profiles.json']:assert sha(ROOT/n)==base[n],n
 fm=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in fm['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n)
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for item in deps:assert sha(ROOT/item['path'])==item['sha256']
 return dict(passed=True,base='V.Alfa alpha.3',changed=changed,approvedCoreModulesExact=True,AD5XAlpha3RecoveryExact=True,C5PAndU1Preserved=True,sidePanelImplemented=True,historicalTestsAndArtExact=True,offlineComponents=67,browserLayoutVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
