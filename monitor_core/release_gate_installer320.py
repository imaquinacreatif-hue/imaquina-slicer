"""Installer-only gate against the exact published3.2.0-dev source checkpoint."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='b70433ef5f7eabc565b6fa599e772b2897a71b339d1d5c7475ca97fb8301faec'
ALLOWED=set('AGENTS.md FUNCIONES_APROBADAS_BASE_28.json fleet_protocol_manifest.json installer_translations.json offline_manifest.json protocol_reference/translations.json release_info.py requirements-offline.lock setup_windows.ps1 setup_worker.ps1 translations.json'.split())
ADDED=set('REGRESION_INSTALADOR_BASE_3_2_0_DEV.json release_gate_installer320.py VALIDACION_3_2_0_TEST.json LEEME_3_2_0_TEST.md RESOLUCION_OFFLINE_3_2_0_TEST.json tests/test_http_320_installer.py tests/test_offline_320_installer.py packaging/package320_installer.py'.split())
FIXTURES=['setup_windows.ps1','setup_worker.ps1','translations.json','installer_translations.json','offline_manifest.json']
ADDED.update('tests/fixtures/base320dev/'+n for n in FIXTURES)
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);base=root/'REGRESION_INSTALADOR_BASE_3_2_0_DEV.json'
 if sha(base)!=BASE_PIN:raise ValueError('Development source reference changed')
 old=json.loads(base.read_text())['files'];offline=json.loads((root/'offline_manifest.json').read_text())['files']
 added_allowed=ADDED|{x['path'] for x in offline}
 changed=[n for n,h in old.items() if not (root/n).is_file() or sha(root/n)!=h]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected=sorted((set(changed)-ALLOWED)|(set(added)-added_allowed))
 for n in FIXTURES:
  if sha(root/'tests/fixtures/base320dev'/n)!=old[n]:unexpected.append('changed installer fixture: '+n)
 if unexpected:raise ValueError('Out-of-scope changes: '+', '.join(unexpected))
 return dict(base='3.2.0-dev',baseFiles=len(old),unchanged=len(old)-len(changed),changed=changed,added=added,historicalInputsUnmodified=sum(n.startswith('tests/') for n in old),connectorAnimationCameraDetectorChanged=False,passed=True)
def run():
 import release_gate as previous,release_gate_fleet as dev
 result=dict(version='3.2.0-test',base='3.2.0-dev',passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineTestInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, already authorized in3.1.2; motion runtime unchanged','http_320':'http_320_installer, release identity assertion only','previous_release_311':'installer320.preserve, exact immediately preceding development ZIP','preservation_314':'installer320.preserve, no functional changes against development; historical tests retained','surgical_314':'fleet_preservation_320, retained old read/control/capture bodies','discovery_ui_313':'discovery_ui_320, retained FlashForge and pending semantics with native vendor credentials'})
 failures=[]
 def check(name,args,expected_failure=False,env=None):
  start=time.monotonic()
  try:
   p=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120,env=env)
   ok=p.returncode!=0 and 'counter must not teleport or rewind' in p.stdout if expected_failure else p.returncode==0
   row=dict(test=name,passed=ok,seconds=round(time.monotonic()-start,3),output=p.stdout,expectedFailure=expected_failure)
  except (OSError,subprocess.TimeoutExpired) as e:row=dict(test=name,passed=False,output=str(e))
  result['tests'].append(row);print(('PASS ' if row['passed'] else 'FAIL ')+name,flush=True)
  if not row['passed']:failures.append(name)
 check('approved_baseline',[sys.executable,'verify_baseline.py'])
 check('rejects_original_bad_supervisor',['node','tests/test_clock_regression_312.cjs'],True,dict(os.environ,CLOCK_MODULE=str(ROOT/'tests/fixtures/motion_supervisor_v3_1_1.js')))
 for name in previous.NODE_TESTS:
  if name=='supervised_motion_v3':name='clock_regression_312'
  check(name,['node','tests/test_'+name+'.cjs'])
 for name in previous.PY_TESTS:
  if name=='previous_release_311':continue
  if name=='http_311':name='http_320_installer'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*dev.TESTS,'offline_320_installer']:
  if name=='http_320':continue
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('discovery_ui_320',['node','tests/test_discovery_ui_320.cjs'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h];failures+=result['referenceMismatch']
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[x['path'] for x in offline if not (ROOT/x['path']).is_file() or sha(ROOT/x['path'])!=x['sha256']];failures+=result['offlineMismatch'];result['offlineComponentsVerified']=len(offline)
 resolution=json.loads((ROOT/'RESOLUCION_OFFLINE_3_2_0_TEST.json').read_text());assert resolution['lockSha256']==sha(ROOT/'requirements-offline.lock') and resolution['packagesResolved']==59
 result['offlineResolution']=resolution;result['failures']=failures;result['passed']=not failures;result['offlineTestInstallerReady']=not failures;result['preservation']=preserve()
 result['limitations']=['Windows installation and physical printers are not available in this environment.','One historical relay case skips an absent external fixture; see captured output.','SACP/SDCP job-file download, U1 native LAN and Bambu native video remain unimplemented, as disclosed before this packaging request.','Thirty-session isolation uses mocked transports, not thirty live cameras.','Physical timing accuracy and fault detection cannot be certified by these automated regressions.']
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_0_TEST.json'}
 (ROOT/'VALIDACION_3_2_0_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Installer blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
