"""Alpha2 extends Alpha1 only with authorized screen/material wrappers."""
from pathlib import Path
import json,hashlib,zipfile
import release_gatealfa
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','bridge.py','panel.html','protocol_reference/panel.html','ImaquinaPrint.spec','release_info.py','fleet_protocol_manifest.json'}
def preserve():
 previous=release_gatealfa.preserve();base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_1.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 with zipfile.ZipFile(ROOT.parent/'deliveryalfa/Imaquina_Print_V_Alfa_Codigo_y_Pruebas.zip') as z:
  old=lambda n:z.read('Imaquina_Print_V_Alfa/'+n).decode()
  assert (ROOT/'bridge.py').read_text().replace("'/machine_screen.js':'machine_screen.js','/ad5x_material_recovery.js':'ad5x_material_recovery.js',",'')==old('bridge.py'),'bridge changes beyond static routes'
  assert (ROOT/'panel.html').read_text().replace('<script src="/ad5x_material_recovery.js"></script><script src="/machine_screen.js"></script>','')==old('panel.html')
  assert (ROOT/'ImaquinaPrint.spec').read_text().replace("'machine_screen.js','ad5x_material_recovery.js',",'')==old('ImaquinaPrint.spec')
  assert (ROOT/'release_info.py').read_text().replace('0.1.0-alpha.2','0.1.0-alpha.1').replace('2026-11-20-alfa2','2026-11-20-alfa1')==old('release_info.py')
  for n in ['panel.js','models.js','gcode_timing.js','layer_playback_clock.js','machine_scenes.js','cartesian_scene_alfa.js','gcode_file_colors.js','machine_profiles.json','machine_registry.py','creator_support.py']:
   assert sha(ROOT/n)==base[n],n
 return dict(passed=True,base='V.Alfa alpha.1',changed=changed,priorGate=previous,allApprovedCoreModulesExact=True,bridgeOnlyStaticRoutes=True,AD5XMaterialCorrectionIsolated=True,screenOverlaySeparate=True,physicalPrinterVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
