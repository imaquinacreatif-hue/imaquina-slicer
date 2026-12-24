"""Alpha7 adds an isolated read-only publisher; approved machine engines exact."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'desktop.py','bridge.py','panel.html','protocol_reference/panel.html','ImaquinaPrint.spec','fleet_protocol_manifest.json','release_info.py','FUNCIONES_APROBADAS_BASE_28.json','AGENTS.md'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_6.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa6/Imaquina_Print_V_Alfa_6_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_6/'+n).decode()
  desktop=(ROOT/'desktop.py').read_text().replace(" if len(sys.argv)==2 and sys.argv[1]=='--remote-publisher':\n  from remote_link import publisher_main\n  publisher_main();return\n",'').replace("\n remote=__import__('remote_link').start(bridge)",'').replace('  if remote:remote.stop()\n','');assert desktop==old('desktop.py')
  bridge=(ROOT/'bridge.py').read_text().replace("'/remote_access_ui.js':'remote_access_ui.js',",'').replace("  if u.path=='/api/remote-access':self.send_json(__import__('remote_link').status());return\n",'');assert bridge==old('bridge.py')
  assert (ROOT/'panel.html').read_text().replace('<script src="/remote_access_ui.js"></script>','')==old('panel.html')
  spec=(ROOT/'ImaquinaPrint.spec').read_text().replace("hiddenimports=['remote_snapshot','remote_link',","hiddenimports=[").replace("'remote_access_ui.js',",'');assert spec==old('ImaquinaPrint.spec')
  release=(ROOT/'release_info.py').read_text().replace('0.1.0-alpha.7','0.1.0-alpha.6').replace('2026-11-23-alfa7','2026-11-22-alfa6');assert release==old('release_info.py')
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['models.js','panel.js','gcode_timing.js','machine_scenes.js','ad5x_material_recovery.js','machine_activity_panel.js','machine_phase.js','machine_screen.js','candidate_materials.py','creator_gcode.py','recovery_scan.py','auto_gcode.py','camera.py','creator_camera.py','moonraker_camera.py','vision.py','native_detector.py','fleet_runtime.py','moonraker_transport.py','fleet_creality.py','fleet_bambu.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 m=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in m['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256']
 return dict(passed=True,base='V.Alfa alpha.6',changed=changed,approvedPrinterAdaptersExact=True,approvedAnimationAndControlsExact=True,Alpha5PhaseAndScrollExact=True,Alpha6FileRecoveryExact=True,Alpha3RecoveryExact=True,cameraAndAIEnginesExact=True,assetsAndHistoricalTestsExact=True,offlineComponents=67,remoteScope='Owner-only telemetry and periodic camera images; no remote printer commands',windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
