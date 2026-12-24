"""Creality-only gate against the exact published V3.1.3 runtime."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='d530b19056966d24d9d5efec52d592ea779b6a1627c8b0b65f759a0a9a7b4bde'
ASSOCIATED={'AGENTS.md', 'ImaquinaPrint.spec', 'offline_manifest.json', 'bridge.py', 'fleet_protocol_manifest.json', 'FUNCIONES_APROBADAS_BASE_28.json', 'installer_translations.json', 'auto_gcode.py', 'release_info.py', 'setup_windows.ps1', 'setup_worker.ps1', 'protocol_reference/translations.json', 'translations.json'}
NEW_RUNTIME={'creality_monitor.py','REGRESION_ENDER_BASE_3_1_3.json','ALCANCE_ENDER_3_1_4.json','LEEME_3_1_4.md','release_gate_ender.py','VALIDACION_3_1_4.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);baseline=root/'REGRESION_ENDER_BASE_3_1_3.json'
 if sha(baseline)!=BASE_PIN:raise ValueError('Previous runtime reference changed')
 old=json.loads(baseline.read_text());allowed=ASSOCIATED
 changed=[n for n,h in old.items() if not (root/n).is_file() or sha(root/n)!=h]
 unexpected=[n for n in changed if n not in allowed]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(x in ('tests','packaging','__pycache__') or x.startswith('.') for x in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected+= [n for n in added if n not in NEW_RUNTIME]
 # Recovered historical tests must be exactly the attested V3.1.2 inputs.
 inputs={n:h for n,h in json.loads((root/'VALIDACION_3_1_3.json').read_text())['runtimeHashes'].items() if n.startswith('tests/')}
 altered_tests=[n for n,h in inputs.items() if not (root/n).is_file() or sha(root/n)!=h]
 if unexpected or altered_tests:raise ValueError('Out-of-scope change: '+', '.join(unexpected+altered_tests))
 return dict(base='3.1.3',baseRuntimeFiles=len(old),unchanged=len(old)-len(changed),changed=changed,functionalChanges=['bridge.py','auto_gcode.py','creality_monitor.py'],associatedChanges=sorted(ASSOCIATED),added=sorted(added),unexpected=[],historicalTestInputsVerified=len(inputs),passed=True)
def run():
 import release_gate as previous
 result=dict(version='3.1.4',base='3.1.3',passed=False,preservation=preserve(),physicalPrinterVerified=False,windowsInstallationVerified=False,browserVisualVerified=False,tests=[],supersededTests={'surgical_313':'surgical_314: only two Creality bridge entry points and its isolated auto acquisition branch may change; all other contents identical.','supervised_motion_v3':'clock_regression_312: the former expected a layer-counter time jump; original file retained unchanged.','discovery_projection_39.Discovery.fixture':'flashforge_discovery_313: add the empty READINGS cache to the historical backend fixture; original assertions retained.','http_311':'http_314: version assertion only.','previous_release_311':'preservation_314: compare the currently preceding runtime.'},limitations=['Physical multibrand discovery and Windows installation are not verified. Protocol discovery tests use local emulators.','No complete 16 MB G-code or physical position history was attached. Timing feedback inputs are real; the continuous continuation is controlled.','The command planner remains an estimate. Removing erroneous display jumps does not establish exact physical nozzle synchronization.','A historical relay case skips an absent external fixture. Windows execution and physical printers were not available.'])
 failures=[]
 def check(label,args,expected_failure=False,env=None):
  start=time.monotonic();p=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120,env=env)
  ok=(p.returncode!=0 and 'counter must not teleport or rewind' in p.stdout) if expected_failure else p.returncode==0
  result['tests'].append(dict(test=label,passed=ok,seconds=round(time.monotonic()-start,3),output=p.stdout,expectedFailure=expected_failure))
  print(('PASS ' if ok else 'FAIL ')+label,flush=True)
  if not ok:failures.append(label)
 check('approved_baseline',[sys.executable,'verify_baseline.py'])
 check('regression_rejects_original_supervisor',['node','tests/test_clock_regression_312.cjs'],True,dict(os.environ,CLOCK_MODULE=str(ROOT/'tests/fixtures/motion_supervisor_v3_1_1.js')))
 for name in previous.NODE_TESTS:
  if name=='supervised_motion_v3':name='clock_regression_312'
  check(name,['node','tests/test_'+name+'.cjs'])
 for name in previous.PY_TESTS:
  name={'http_311':'http_314','previous_release_311':'preservation_314'}.get(name,name)
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('surgical_314',[sys.executable,'tests/test_surgical_314.py'])
 check('creality_monitor_314',[sys.executable,'tests/test_creality_monitor_314.py'])
 check('multibrand_313',[sys.executable,'tests/test_multibrand_313.py'])
 check('discovery_ui_313',['node','tests/test_discovery_ui_313.cjs'])
 check('historical_flashforge_discovery',[sys.executable,'tests/test_flashforge_discovery_313.py'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h]
 offline=json.loads((ROOT/'offline_manifest.json').read_text())
 result['offlineMismatch']=[x['path'] for x in offline['files'] if sha(ROOT/x['path'])!=x['sha256']]
 result['offlineFilesVerified']=len(offline['files'])
 failures+=result['referenceMismatch']+result['offlineMismatch'];result['preservation']=preserve()
 result['failures']=failures;result['passed']=not failures
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(x=='__pycache__' or x.startswith('.') for x in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_1_4.json'}
 (ROOT/'VALIDACION_3_1_4.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Release blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
