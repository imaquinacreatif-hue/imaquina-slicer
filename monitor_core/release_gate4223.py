"""Enforce user-approved AD5X/U1 scenes and file-colour-only C5P change."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
ALLOWED={'AGENTS.md','FUNCIONES_APROBADAS_BASE_28.json','ImaquinaPrint.spec','bridge.py','fleet_protocol_manifest.json','offline_manifest.json','panel.html','protocol_reference/panel.html','release_info.py','setup_windows.ps1','setup_worker.ps1','translations.json','protocol_reference/translations.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_22_TEST.json').read_text());changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h];assert not set(changed)-ALLOWED,changed
 for n in ['models.js','panel.js','parse_worker.js','packed_model.js','pipeline.js','gcode_timing.js','layer_playback_clock.js','surface_path_cache.js','printer_visuals.js','catalog_visuals.js','printer-catalog.json','vision.py','camera.py','moonraker_transport.py']:assert sha(ROOT/n)==base[n],n
 import verify_baseline;verify_baseline.verify()
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in manifest['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67 and deps==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in deps:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 assets=json.loads((ROOT/'assets/printers/approved-machine-scenes-4223.json').read_text())
 for image in assets['assets']:assert sha(ROOT/image['path'])==image['sha256']
 archive=ROOT.parent/'delivery4222/Imaquina_Print_4_2_22_Test_Codigo_y_Pruebas.zip'
 with zipfile.ZipFile(archive) as z:
  for n in z.namelist():
   rel=n.split('/',1)[-1]
   if rel.startswith('tests/') and not n.endswith('/'):assert hashlib.sha256(z.read(n)).hexdigest()==sha(ROOT/rel),rel
  translations=json.loads(z.read('Imaquina_Print_4_2_22_Test/translations.json'))
 current=json.loads((ROOT/'translations.json').read_text());assert all(current[k]==v for k,v in translations.items());assert set(current)-set(translations)<= {'Colores del G-code'}
 html=(ROOT/'panel.html').read_text();assert '/machine_scenes.js' in html and '/gcode_file_colors.js' in html and 'src="/catalog_visuals.js"' not in html and 'src="/printer_visuals.js"' not in html
 return dict(base='4.2.22-test',changed=changed,unchanged=len(base)-len(changed),approvedArtHashesVerified=True,allHistoricalTestsPreserved=True,offlineComponentsVerified=67,protectedFunctionsPreserved=True,originalParserGeometryClocksAndPerformanceCacheExact=True,scope='AD5X/U1 scenes; G-code colours on AD5X/U1/C5P; other machines deferred')
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
