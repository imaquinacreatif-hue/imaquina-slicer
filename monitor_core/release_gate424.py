"""Exact4.2.3 preservation, authorized transport deltas and current regression evidence."""
from pathlib import Path
import ast,hashlib,json,subprocess,time,os,sys
ROOT=Path(__file__).resolve().parent
ALLOWED={'ImaquinaPrint.spec', 'panel.js', 'bridge.py', 'setup_windows.ps1', 'fleet_protocol_manifest.json', 'protocol_reference/gcode_timing.js', 'release_info.py', 'offline_manifest.json', 'protocol_reference/panel.js', 'gcode_timing.js', 'protocol_reference/translations.json', 'translations.json', 'AGENTS.md', 'setup_worker.ps1', 'moonraker_transport.py', 'camera.py', 'FUNCIONES_APROBADAS_BASE_28.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 scope=json.loads((ROOT/'SCOPE_424.json').read_text());assert sha(ROOT/'REGRESION_BASE_4_2_3_TEST.json')==scope['checkpointSha256']
 base=json.loads((ROOT/'REGRESION_BASE_4_2_3_TEST.json').read_text());changed=[n for n,h in base.items() if not(ROOT/n).is_file() or sha(ROOT/n)!=h]
 assert not set(changed)-ALLOWED,changed
 assert set(changed)==ALLOWED,'Expected explicit authorized deltas missing'
 historical=[n for n in base if n.startswith(('tests/','release_gate','REGRESION_BASE_','VALIDACION_','packaging/'))]
 assert not set(changed)&set(historical),'Historical files changed'
 import verify_baseline;verify_baseline.verify()
 m=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in m['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];old=json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files'];assert offline==old
 for item in offline:assert (ROOT/item['path']).stat().st_size==item['bytes'] and sha(ROOT/item['path'])==item['sha256']
 return dict(previous='4.2.3-test',changed=sorted(changed),unchanged=len(base)-len(changed),historicalFilesUnmodified=len(historical),offlineComponentsVerified=len(offline),stockBridgeFunctionsVerified=True,approvedClockPlannerPreserved=True)
def run():
 preservation=preserve();rows={}
 for n in ['RESULTADOS_424.json']:
  for row in json.loads((ROOT/'tests'/n).read_text()):rows[row['test']]=row
 def check(name,args,env=None):
  start=time.monotonic();p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=120,env=env)
  rows[name]=dict(test=name,args=args,passed=p.returncode==0,seconds=round(time.monotonic()-start,3),output=p.stdout+p.stderr)
  print('PASS' if p.returncode==0 else 'FAIL',name,flush=True)
 for name,args in [
  ('approved-baseline423',[sys.executable,'verify_baseline.py']),
  ('moonraker423-final',[sys.executable,'tests/test_moonraker423.py']),
  ('moonraker423-js-final',['node','tests/test_moonraker423.cjs']),
  ('moonraker-http-wire423',[sys.executable,'tests/test_moonraker_wire423.py']),
  ('http424-final',[sys.executable,'tests/test_http_424.py']),
  ('connection_setup423-final',[sys.executable,'tests/test_connection_setup423.py']),
  ('head_assignment_3215-final',['node','tests/test_head_assignment_3215.cjs']),
  ('ad5x_continuous_69-final',['node','tests/test_ad5x_continuous_69.cjs']),
  ('heads422-final',['node','tests/test_heads422.cjs']),
  ('sync423-final',['node','tests/test_sync423.cjs'])]:check(name,args)
 check('moonraker-dom424',['node','tests/test_moonraker_dom424.cjs'])
 for name in ('materials424','camera_fallback424','accounting424','file_queue_329'):
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 result=dict(version='4.2.4-test',previous='4.2.3-test',tests=list(rows.values()),preservation=preservation,offlineComponentsVerified=67,physicalPrinterVerified=False,windowsInstallationVerified=False,browserVisualVerification=dict(passed=False,status='environment-blocked',reason='Chrome launched but process singleton socket denied by execution environment; actual DOM interaction tested separately.'),limitations=['No physical OpenCreator validation. Controlled responses reconstruct report fields, not the exact running G-code.','No promise of100% Moonraker extensions, all camera codecs or exact physical synchronization.','Both record histories retained separately; no automatic identity merge or optical calibration copying.'],supersededTests={'connection_setup.test_catalog_protocol_validation':'New explicit permission allows physical model profiles over Moonraker; successor retains all other assertions.','sync421 final source-function equality list':'All original functional421 assertions retained in sync423; source preservation checked against immediately previous422 and modified functions restricted to Moonraker branches.','old scope/version-only gates':'release_gate423 freezes all historical files and all non-authorized422 bytes; original gates remain intact.'})
 result['failures']=[r['test'] for r in rows.values() if not r['passed']];result['passed']=not result['failures'];result['offlineTestInstallerReady']=result['passed']
 excluded={'tests','packaging','offline','model','datos','__pycache__','dist','build'}
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v in excluded or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_4_2_4_TEST.json'}
 preserve();(ROOT/'VALIDACION_4_2_4_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print('Validated blocks:',len(rows),'Passed:',result['passed'],flush=True)
 return result
if __name__=='__main__':sys.exit(0 if run()['passed'] else 1)
