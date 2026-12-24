"""Only two U1 modules change; all other printer code exact published Alpha9."""
from pathlib import Path
import hashlib,json,zipfile,re
ROOT=Path(__file__).resolve().parent
ALLOWED={'snapmaker_u1_live.js','snapmaker_u1_camera.py','protocol_reference/snapmaker_u1_live.js','AGENTS.md','release_info.py','fleet_protocol_manifest.json','FUNCIONES_APROBADAS_BASE_28.json'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_9.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent.parent/'u1_alfa10_base/Imaquina_Print_V_Alfa_9_Codigo_y_Pruebas.zip') as z:
  old=z.read('Imaquina_Print_V_Alfa_9/snapmaker_u1_live.js').decode();new=(ROOT/'snapmaker_u1_live.js').read_text()
  assert re.search(r' function selected\([^\n]+',new)[0]==re.search(r' function selected\([^\n]+',old)[0],'U1 identity gate changes forbidden'
  release=(ROOT/'release_info.py').read_text().replace('0.1.0-alpha.10','0.1.0-alpha.9').replace('2026-11-27-alfa10','2026-11-27-alfa9');assert release==z.read('Imaquina_Print_V_Alfa_9/release_info.py').decode()
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['panel.js','models.js','gcode_timing.js','bridge.py','desktop.py','setup_worker.ps1','ImaquinaPrint.spec','snapmaker_u1.py','moonraker_transport.py','moonraker_camera.py','camera.py','creator_camera.py','vision.py','native_detector.py','ad5x_material_recovery.js','fleet_creality.py','fleet_bambu.py','machine_scenes.js','cartesian_scene_alfa.js','machine_profiles.json','live_view_surfaces.js','creator_support.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256']
 return dict(passed=True,base='V.Alfa alpha.9',changed=changed,scope='Snapmaker U1 only',allOtherProductionFilesByteExact=True,U1IdentityGateExact=True,sharedParserRendererClocksControlsAndAIExact=True,allOriginalCameraReadersExact=True,historicalTestsAndImagesExact=True,offlineComponents=67,cameraPollBudgetMaxHz=5,nativeCameraFPSGuaranteed=False,exactDragonGcodeAvailableToDeveloper=False,globalOtherPrinterFreezeFixDeferred=True,windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
