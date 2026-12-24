from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parent
ALLOWED={'native_detector.py','spaghetti_detail.py','vision.py','vision_frame_pipeline.py','layer_camera.py','release_info.py','setup_windows.ps1','setup_worker.ps1','models.js','panel.js','fleet_protocol_manifest.json','offline_manifest.json','protocol_reference/models.js','protocol_reference/panel.js','FUNCIONES_APROBADAS_BASE_28.json','AGENTS.md','bridge.py','panel.html','protocol_reference/panel.html','ImaquinaPrint.spec','fault_context.py','layer_inspection.py'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_17_BORRADOR.json').read_text())
 changed=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changed)-ALLOWED,changed
 import verify_baseline;verify_baseline.verify()
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in manifest['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 dep=json.loads((ROOT/'offline_manifest.json').read_text())['files']
 assert len(dep)==67 and dep==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in dep:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 assert all(not n.startswith('tests/') for n in changed)
 return dict(base='4.2.17-borrador',changed=changed,unchanged=len(base)-len(changed),allHistoricalTestsPreserved=True,offlineComponentsVerified=67,protectedFunctionsPreserved=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
