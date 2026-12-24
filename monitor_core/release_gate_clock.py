"""Exclusive clock-fix gate against the exact published V3.1.1 runtime."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='62d30ee0f86081ec521f8f77560326cc2dcfe7a1eac419060b3efe3b50ec43b8'
ASSOCIATED={'protocol_reference/motion_supervisor.js','fleet_protocol_manifest.json','release_info.py','setup_windows.ps1','setup_worker.ps1','translations.json','installer_translations.json','offline_manifest.json','protocol_reference/translations.json','FUNCIONES_APROBADAS_BASE_28.json','AGENTS.md'}
NEW_RUNTIME={'REGRESION_RELOJ_BASE_3_1_1.json','ALCANCE_RELOJ_3_1_2.json','LEEME_3_1_2.md','release_gate_clock.py','VALIDACION_3_1_2.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);baseline=root/'REGRESION_RELOJ_BASE_3_1_1.json'
 if sha(baseline)!=BASE_PIN:raise ValueError('Previous runtime reference changed')
 old=json.loads(baseline.read_text());allowed=ASSOCIATED|{'motion_supervisor.js'}
 changed=[n for n,h in old.items() if not (root/n).is_file() or sha(root/n)!=h]
 unexpected=[n for n in changed if n not in allowed]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(x in ('tests','packaging','__pycache__') or x.startswith('.') for x in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected+= [n for n in added if n not in NEW_RUNTIME]
 # Recovered historical tests must be exactly the attested V3.1.1 inputs.
 inputs=json.loads((root/'VALIDACION_3_1_1.json').read_text())['testInputHashes']
 altered_tests=[n for n,h in inputs.items() if not (root/n).is_file() or sha(root/n)!=h]
 if unexpected or altered_tests:raise ValueError('Out-of-scope change: '+', '.join(unexpected+altered_tests))
 return dict(base='3.1.1',baseRuntimeFiles=len(old),unchanged=len(old)-len(changed),changed=changed,functionalChanges=['motion_supervisor.js'],associatedChanges=sorted(ASSOCIATED),added=sorted(added),unexpected=[],historicalTestInputsVerified=len(inputs),passed=True)
def run():
 import release_gate as previous
 result=dict(version='3.1.2',base='3.1.1',passed=False,preservation=preserve(),physicalPrinterVerified=False,windowsInstallationVerified=False,browserVisualVerified=False,tests=[],supersededTests={'supervised_motion_v3':'clock_regression_312: the former expected a layer-counter time jump; original file retained unchanged.','http_311':'http_312: version assertion only.','previous_release_311':'preservation_312: compare the currently preceding runtime.'},limitations=['No complete 16 MB G-code or physical position history was attached. Timing feedback inputs are real; the continuous continuation is controlled.','The command planner remains an estimate. Removing erroneous display jumps does not establish exact physical nozzle synchronization.','A historical relay case skips an absent external fixture. Windows execution and physical printers were not available.'])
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
  name={'http_311':'http_312','previous_release_311':'preservation_312'}.get(name,name)
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h]
 offline=json.loads((ROOT/'offline_manifest.json').read_text())
 result['offlineMismatch']=[x['path'] for x in offline['files'] if sha(ROOT/x['path'])!=x['sha256']]
 result['offlineFilesVerified']=len(offline['files'])
 failures+=result['referenceMismatch']+result['offlineMismatch'];result['preservation']=preserve()
 result['failures']=failures;result['passed']=not failures
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(x=='__pycache__' or x.startswith('.') for x in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_1_2.json'}
 (ROOT/'VALIDACION_3_1_2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Release blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
