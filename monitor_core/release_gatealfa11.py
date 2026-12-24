"""Revision11 explicit scope against the exact published revision10 source archive."""
from pathlib import Path
import hashlib,json,zipfile,ast,re
ROOT=Path(__file__).resolve().parent
ALLOWED={'ImaquinaPrint.spec','bridge.py','creator_live.js','desktop.py','machine_scenes.js','moonraker_transport.py','network_discovery.py','network_recovery.py','panel.html','panel.js','snapmaker_u1_live.js','release_info.py','AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','fleet_protocol_manifest.json'}
ALLOWED|={'protocol_reference/'+n for n in ['creator_live.js','machine_scenes.js','panel.html','panel.js','snapmaker_u1_live.js']}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_10.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 source=ROOT.parent.parent/'alfa11_base/Imaquina_Print_V_Alfa_10_Codigo_y_Pruebas.zip'
 with zipfile.ZipFile(source) as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_10/'+n).decode()
  bridge=(ROOT/'bridge.py').read_text().replace("  if u.path=='/api/fleet-compatibility':self.send_json(__import__('local_network').compatibility(__import__(__name__)));return\n",'').replace("'/responsive_runtime.js':'responsive_runtime.js','/fleet_network_ui.js':'fleet_network_ui.js',",'');assert bridge==old('bridge.py')
  assert (ROOT/'desktop.py').read_text().replace(' __import__("desktop_responsiveness").configure()\n','')==old('desktop.py')
  moon=(ROOT/'moonraker_transport.py').read_text().replace(' if __import__("snapmaker_u1").matches(p):\n  d.update(__import__("snapmaker_u1").telemetry(p,objs,mapping))\n  d["u1FileCursor"]=__import__("u1_file_cursor").evidence(b,p,filename,vs)',' if __import__("snapmaker_u1").matches(p):d.update(__import__("snapmaker_u1").telemetry(p,objs,mapping))');assert moon==old('moonraker_transport.py')
  scene=(ROOT/'machine_scenes.js').read_text();scene=re.sub(r"  if\(profile.id==='snapmaker-u1'\)\{\n.*?\n  \}\n",'',scene,flags=re.S);assert scene==old('machine_scenes.js'),'Non-U1 scene changes forbidden'
  for n in base:
   if n.startswith(('assets/','tests/')):assert sha(ROOT/n)==base[n],n
  for n in ['models.js','gcode_timing.js','layer_playback_clock.js','parse_worker.js','packed_model.js','surface_path_cache.js','ad5x_material_recovery.js','machine_profiles.json','cartesian_scene_alfa.js','live_view_surfaces.js','snapmaker_u1.py','snapmaker_u1_camera.py','moonraker_camera.py','camera.py','creator_camera.py','vision.py','alerts.py','native_detector.py','fleet_creality.py','fleet_bambu.py','creator_support.py','setup_worker.ps1','setup_windows.ps1']:
   assert sha(ROOT/n)==base[n],n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256']
 return dict(passed=True,base='V.Alfa alpha.10',changed=changed,scope='Six authorized improvements: U1 tracking/bed, camera ownership, UI responsiveness, local network, evidence matrix',parserGeometryTimingControlsAndAIExact=True,otherPrinterNativeAdaptersExact=True,AD5XAndC5PRenderingBranchesExact=True,historicalTestsAndImagesExact=True,offlineComponents=67,physicalCursorNotClaimed=True,windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
