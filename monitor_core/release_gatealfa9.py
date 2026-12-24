"""U1-only deltas against published Alpha8. Other printer implementations exact."""
from pathlib import Path
import hashlib,json,zipfile,ast
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','fleet_protocol_manifest.json','release_info.py','ImaquinaPrint.spec','panel.html','protocol_reference/panel.html','bridge.py','moonraker_transport.py','moonraker_camera.py'}
TRANSPORT_CAMERA=' if __import__("snapmaker_u1").matches(p):\n  native=__import__("snapmaker_u1").camera(p)\n  if native:return native\n'
TRANSPORT_DATA=' if __import__("snapmaker_u1").matches(p):d.update(__import__("snapmaker_u1").telemetry(p,objs,mapping))\n'
CAMERA_GUARD='  if __import__("snapmaker_u1").matches(self.p) and not self.p.get("camera") and urllib.parse.urlsplit(self.p.get("cameraReported","")).path=="/server/files/camera/monitor.jpg":return __import__("snapmaker_u1_camera").run(self)\n'
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_8.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent.parent/'u1_alfa9_base/Imaquina_Print_V_Alfa_8_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_8/'+n).decode()
  assert (ROOT/'moonraker_transport.py').read_text().replace(TRANSPORT_CAMERA,'').replace(TRANSPORT_DATA,'')==old('moonraker_transport.py')
  assert (ROOT/'moonraker_camera.py').read_text().replace(CAMERA_GUARD,'')==old('moonraker_camera.py')
  assert (ROOT/'bridge.py').read_text().replace("'/snapmaker_u1_live.js':'snapmaker_u1_live.js',",'')==old('bridge.py')
  assert (ROOT/'panel.html').read_text().replace('<script src="/snapmaker_u1_live.js"></script>','')==old('panel.html')
  assert (ROOT/'ImaquinaPrint.spec').read_text().replace("'snapmaker_u1_live.js',",'').replace("'snapmaker_u1','snapmaker_u1_camera',",'')==old('ImaquinaPrint.spec')
  release=(ROOT/'release_info.py').read_text().replace('0.1.0-alpha.9','0.1.0-alpha.8').replace('2026-11-27-alfa9','2026-11-24-alfa8');assert release==old('release_info.py')
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['panel.js','models.js','gcode_timing.js','dashboard.js','machine_scenes.js','cartesian_scene_alfa.js','surface_path_cache.js','ad5x_material_recovery.js','machine_activity_panel.js','machine_phase.js','machine_screen.js','candidate_materials.py','creator_gcode.py','recovery_scan.py','auto_gcode.py','camera.py','creator_camera.py','creator_live.js','vision.py','native_detector.py','fleet_runtime.py','fleet_creality.py','fleet_bambu.py','machine_profiles.json','live_view_surfaces.js','desktop.py','setup_worker.ps1','creator_support.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256']
 return dict(passed=True,base='V.Alfa alpha.8',changed=changed,scope='Snapmaker U1 only',otherPrinterNativeBranchesByteExact=True,sharedRendererParserTimingAndControlsByteExact=True,AIAndOriginalCameraReadersByteExact=True,Alpha3_5_6_8FixesByteExact=True,historicalTestsAndImagesExact=True,offlineComponents=67,globalBackgroundFreezeFixDeferred=True,windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
