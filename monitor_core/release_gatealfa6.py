"""Limit Alpha6 to common local file filtering and metadata-cache identity."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'creator_gcode.py','recovery_scan.py','auto_gcode.py','AGENTS.md','ImaquinaPrint.spec','release_info.py','FUNCIONES_APROBADAS_BASE_28.json'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_5.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa5/Imaquina_Print_V_Alfa_5_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa_5/'+n).decode()
  s=(ROOT/'recovery_scan.py').read_text().replace("r.get('machineModel'),r.get('planned'),required","r.get('machineModel'),required");assert s==old('recovery_scan.py')
  s=(ROOT/'ImaquinaPrint.spec').read_text().replace("hiddenimports=['candidate_materials',","hiddenimports=[");assert s==old('ImaquinaPrint.spec')
  s=(ROOT/'release_info.py').read_text().replace('0.1.0-alpha.6','0.1.0-alpha.5').replace('2026-11-22-alfa6','2026-11-21-alfa5');assert s==old('release_info.py')
 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 for n,h in base.items():
  if n.startswith(('tests/','assets/')):assert sha(ROOT/n)==h,n
 for n in ['models.js','panel.js','gcode_timing.js','layer_playback_clock.js','machine_scenes.js','machine_activity_panel.js','machine_phase.js','machine_screen.js','ad5x_material_recovery.js','vision.py','camera.py','current_file.py','fleet_runtime.py','moonraker_transport.py','fleet_creality.py','fleet_bambu.py','bridge.py']:assert sha(ROOT/n)==base[n],n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for item in deps:assert sha(ROOT/item['path'])==item['sha256']
 return dict(passed=True,base='V.Alfa alpha.5',changed=changed,commonLocalMaterialFilter=True,rawNativeAdaptersExact=True,approvedAnimationAndControlsExact=True,Alpha5PhaseAndScrollExact=True,Alpha3RecoveryExact=True,assetsAndHistoricalTestsExact=True,offlineComponents=67,windowsVerified=False,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
