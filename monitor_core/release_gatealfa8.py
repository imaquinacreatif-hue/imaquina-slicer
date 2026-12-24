"""Authorized presentation and retirement deltas against the exact Alpha7 delivery."""
from pathlib import Path
import hashlib,json,zipfile,ast
ROOT=Path(__file__).resolve().parent
ALLOWED={'desktop.py','bridge.py','panel.html','protocol_reference/panel.html','panel.js','protocol_reference/panel.js','creator_ui.js','protocol_reference/creator_ui.js','creator_support.py','ImaquinaPrint.spec','setup_worker.ps1','fleet_protocol_manifest.json','release_info.py','FUNCIONES_APROBADAS_BASE_28.json','AGENTS.md','remote_link.py','remote_snapshot.py','remote_access_ui.js','protocol_reference/remote_access_ui.js','REMOTE_DEPLOYMENT_V_ALFA_7.json'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_7.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa6/Imaquina_Print_V_Alfa_6_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_6/'+n).decode()
  assert (ROOT/'desktop.py').read_text()==old('desktop.py')
  assert (ROOT/'bridge.py').read_text().replace("'/live_view_surfaces.js':'live_view_surfaces.js',",'')==old('bridge.py')
  assert (ROOT/'ImaquinaPrint.spec').read_text().replace("'live_view_surfaces.js',",'')==old('ImaquinaPrint.spec')
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa7/Imaquina_Print_V_Alfa_7_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_7/'+n).decode()
  panel=(ROOT/'panel.js').read_text().replace("state.printers.filter(p=>state.mode==='local'&&p.cameraEnabled!==false&&(machineHasCamera(p)||p.protocol==='moonraker'&&reading(p.id)?.cameraReported)).map(p=>`<article class=\"camera-only-card\"", "state.printers.map(p=>`<article class=\"camera-only-card\"")
  assert panel==old('panel.js'),'only camera wall selection changes in core panel'
  assert (ROOT/'panel.html').read_text().replace('/live_view_surfaces.js','/remote_access_ui.js')==old('panel.html')
  assert (ROOT/'creator_ui.js').read_text().replace("!event.attended&&event.source!=='inferred'","!event.attended")==old('creator_ui.js')
  assert (ROOT/'setup_worker.ps1').read_text(encoding='utf-8-sig').replace('__import__("cleanup_retired_remote").clean_default(); ','')==old('setup_worker.ps1').lstrip('\ufeff')
  current=ast.parse((ROOT/'creator_support.py').read_text());previous=ast.parse(old('creator_support.py'))
  for n in previous.body:
   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name not in {'capture_notices','progress_notice','view_records'}:
    other=next(v for v in current.body if isinstance(v,(ast.FunctionDef,ast.AsyncFunctionDef)) and v.name==n.name);assert ast.dump(n)==ast.dump(other),n.name
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['models.js','gcode_timing.js','dashboard.js','machine_scenes.js','cartesian_scene_alfa.js','surface_path_cache.js','ad5x_material_recovery.js','machine_activity_panel.js','machine_phase.js','machine_screen.js','candidate_materials.py','creator_gcode.py','recovery_scan.py','auto_gcode.py','camera.py','creator_camera.py','moonraker_camera.py','creator_live.js','vision.py','native_detector.py','fleet_runtime.py','moonraker_transport.py','fleet_creality.py','fleet_bambu.py']:assert sha(ROOT/n)==base[n],n
 for n in ['remote_link.py','remote_snapshot.py','remote_access_ui.js']:assert not (ROOT/n).exists()
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256']
 return dict(passed=True,base='V.Alfa alpha.7',changed=changed,approvedPrinterAdaptersExact=True,approvedAnimationAndControlsExact=True,Alpha5PhaseAndScrollExact=True,Alpha6FileRecoveryExact=True,Alpha3RecoveryExact=True,cameraAndAIEnginesExact=True,assetsAndHistoricalTestsExact=True,offlineComponents=67,commonPresentationProfiles=['AD5X','U1','C5P','Ender','generic'],nativeFeatureParityCertified=False,windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
