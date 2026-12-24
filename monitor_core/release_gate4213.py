from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parent
ALLOWED={'moonraker_transport.py', 'fleet_protocol_manifest.json', 'dashboard.css', 'protocol_reference/translations.json', 'protocol_reference/panel.js', 'panel.js', 'protocol_reference/models.js', 'gcode_timing.js', 'models.js', 'AGENTS.md', 'FUNCIONES_APROBADAS_BASE_28.json', 'setup_worker.ps1', 'protocol_reference/dashboard.css', 'release_info.py', 'setup_windows.ps1', 'moonraker_materials.py', 'translations.json', 'protocol_reference/gcode_timing.js', 'offline_manifest.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 base=json.loads((ROOT/'REGRESION_BASE_4_2_12_TEST.json').read_text());changes=[n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changes)-ALLOWED,changes
 import verify_baseline;verify_baseline.verify()
 m=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in m['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 dep=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(dep)==67
 assert dep==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files']
 for item in dep:assert sha(ROOT/item['path'])==item['sha256'] and (ROOT/item['path']).stat().st_size==item['bytes']
 return dict(base='4.2.12-visual-test',changed=sorted(changes),unchanged=len(base)-len(changes),offlineComponentsVerified=67,allHistoricalTestsPreserved=True,protectedFunctionsPreserved=True)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
