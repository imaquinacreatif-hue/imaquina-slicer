"""Exact published 4.2.20 preservation and narrowly authorized U1 skin."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'bridge.py','panel.html','ImaquinaPrint.spec','release_info.py','setup_windows.ps1','setup_worker.ps1','offline_manifest.json','fleet_protocol_manifest.json','FUNCIONES_APROBADAS_BASE_28.json','AGENTS.md','protocol_reference/panel.html'}
def sha(p):return hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_20_TEST.json').read_text())
 changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changed)-ALLOWED,changed
 for n in ['models.js','panel.js','packed_model.js','parse_worker.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','camera.py','vision.py','alerts.py','moonraker_transport.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline;verify_baseline.verify()
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in manifest['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 dep=json.loads((ROOT/'offline_manifest.json').read_text())['files']
 assert len(dep)==67 and dep==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in dep:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 archive=ROOT.parent.parent/'recovered/Imaquina_Print_4_2_20_Test_Codigo_y_Pruebas.zip'
 with zipfile.ZipFile(archive) as z:
  for n in z.namelist():
   rel=n.split('/',1)[-1]
   if rel.startswith('tests/') and not n.endswith('/'):assert hashlib.sha256(z.read(n)).hexdigest()==sha(ROOT/rel),rel
 return dict(base='4.2.20-test',changed=changed,unchanged=len(base)-len(changed),allHistoricalTestsPreserved=True,offlineComponentsVerified=67,protectedFunctionsPreserved=True,approvedRendererAndPerformanceCodeUnchanged=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
