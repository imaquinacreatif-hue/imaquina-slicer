"""Catalogue artwork scope; exact4.2.21 functional baseline stays unchanged."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','ImaquinaPrint.spec','bridge.py','fleet_protocol_manifest.json','offline_manifest.json','panel.html','protocol_reference/panel.html','release_info.py','setup_worker.ps1','setup_windows.ps1','printer-catalog.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_21_TEST.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changed)-ALLOWED,changed
 for n in ['models.js','panel.js','printer_visuals.js','packed_model.js','parse_worker.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','vision.py','camera.py','moonraker_transport.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline;verify_baseline.verify()
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in manifest['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 dep=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(dep)==67 and dep==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in dep:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 archive=ROOT.parent/'delivery4221/Imaquina_Print_4_2_21_Test_Codigo_y_Pruebas.zip'
 with zipfile.ZipFile(archive) as z:
  for n in z.namelist():
   rel=n.split('/',1)[-1]
   if rel.startswith('tests/') and not n.endswith('/'):assert hashlib.sha256(z.read(n)).hexdigest()==sha(ROOT/rel),rel
  old=json.loads(z.read('Imaquina_Print_4_2_21_Test/printer-catalog.json'))
 current=json.loads((ROOT/'printer-catalog.json').read_text());assert len(current)==len(old)==60
 for before,after in zip(old,current):
  assert {k:v for k,v in after.items() if k not in ('gcodeImage','gcodeVisualKind')}==before,'Only G-code visual fields may change'
  assert (ROOT/after['gcodeImage'].lstrip('/')).is_file()
 sources=json.loads((ROOT/'assets/printers/catalog-visual-sources.json').read_text())['entries'];assert len(sources)==60
 for entry in sources:assert sha(ROOT/entry['localAsset'].lstrip('/'))==entry['sha256']
 return dict(base='4.2.21-test',changed=changed,unchanged=len(base)-len(changed),allHistoricalTestsPreserved=True,catalogEntries=60,onlyVisualCatalogFieldsAdded=True,offlineComponentsVerified=67,protectedFunctionsPreserved=True,parserClocksAndPerformanceCodeUnchanged=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
