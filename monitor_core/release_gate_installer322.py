"""Installer-only gate against the exact published3.2.0-dev source checkpoint."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='10519a5df15c41a8f498cc4e81920e610b0e29a147729d7136cb56dcb56659b4'
ALLOWED=set(['AGENTS.md', 'FUNCIONES_APROBADAS_BASE_28.json', 'dashboard.js', 'fleet_protocol_manifest.json', 'gcode_timing.js', 'installer_translations.json', 'models.js', 'offline_manifest.json', 'packed_model.js', 'panel.css', 'panel.html', 'panel.js', 'parse_worker.js', 'pipeline.js', 'protocol_reference/gcode_timing.js', 'protocol_reference/models.js', 'protocol_reference/packed_model.js', 'protocol_reference/panel.css', 'protocol_reference/panel.html', 'protocol_reference/panel.js', 'protocol_reference/parse_worker.js', 'protocol_reference/pipeline.js', 'protocol_reference/supervisor_ui.js', 'protocol_reference/translations.json', 'release_info.py', 'setup_windows.ps1', 'setup_worker.ps1', 'supervisor_ui.js', 'translations.json'])
ADDED=set(['REGRESION_BASE_3_2_1_TEST.json', 'LEEME_3_2_2_TEST.md', 'release_gate_installer322.py', 'VALIDACION_3_2_2_TEST.json', 'packaging/package322_installer.py', 'tests/test_large_gcode_322.cjs', 'tests/test_ui_322.cjs', 'tests/test_http_322.py', 'tests/test_offline_322.py', 'tests/test_surgical_322.py', 'tests/test_compact_retry_322.cjs', 'tests/test_worker_322.cjs', 'tests/test_browser_322.cjs', 'tests/test_fleet_preservation_322.py', 'tests/LARGE_GCODE_322.json', 'tests/BROWSER_322.json', 'tests/fixtures/base321test/gcode_timing.js', 'tests/fixtures/base321test/panel.js', 'tests/fixtures/base321test/dashboard.js', 'tests/fixtures/base321test/packed_model.js', 'tests/fixtures/base321test/models.js', 'tests/fixtures/base321test/supervisor_ui.js', 'tests/fixtures/base321test/pipeline.js'])
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);base=root/'REGRESION_BASE_3_2_1_TEST.json'
 if sha(base)!=BASE_PIN:raise ValueError('Published3.2.2-test source reference changed')
 old=json.loads(base.read_text())
 changed=[n for n,h in old.items() if not(root/n).is_file() or sha(root/n)!=h]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected=sorted((set(changed)-ALLOWED)|(set(added)-ADDED))
 for p in (root/'tests/fixtures/base321test').glob('*'):
  if sha(p)!=old[p.name]:unexpected.append('changed source fixture: '+p.name)
 if unexpected:raise ValueError('Out-of-scope changes: '+', '.join(unexpected))
 return dict(base='3.2.1-test',baseFiles=len(old),unchanged=len(old)-len(changed),changed=changed,added=added,historicalInputsUnmodified=sum(n.startswith('tests/') for n in old),passed=True)
def run():
 import release_gate as previous,release_gate_fleet as dev
 result=dict(version='3.2.2-test',base='3.2.1-test',passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineTestInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, already authorized in3.1.2; motion runtime unchanged','http_320':'http_320_installer, release identity assertion only','previous_release_311':'installer320.preserve, exact immediately preceding development ZIP','preservation_314':'installer320.preserve, no functional changes against development; historical tests retained','surgical_314':'fleet_preservation_320, retained old read/control/capture bodies','discovery_ui_313':'discovery_ui_320, retained FlashForge and pending semantics with native vendor credentials'})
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
  if name=='http_311':name='http_322'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*dev.TESTS,'offline_322','ender_321','surgical_322']:
  if name=='http_320':continue
  if name=='fleet_preservation_320':name='fleet_preservation_322'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('gcode_wall_321',['node','tests/test_gcode_wall_321.cjs'])
 check('large_gcode_322',['node','tests/test_large_gcode_322.cjs'])
 check('worker_322',['node','tests/test_worker_322.cjs'])
 check('compact_retry_322',['node','tests/test_compact_retry_322.cjs'])
 check('ui_322',['node','tests/test_ui_322.cjs'])
 check('discovery_ui_320',['node','tests/test_discovery_ui_320.cjs'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h];failures+=result['referenceMismatch']
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[x['path'] for x in offline if not (ROOT/x['path']).is_file() or sha(ROOT/x['path'])!=x['sha256']];failures+=result['offlineMismatch'];result['offlineComponentsVerified']=len(offline)
 resolution=json.loads((ROOT/'RESOLUCION_OFFLINE_3_2_0_TEST.json').read_text());assert resolution['lockSha256']==sha(ROOT/'requirements-offline.lock') and resolution['packagesResolved']==59
 result['offlineResolution']=resolution;result['failures']=failures;result['passed']=not failures;result['offlineTestInstallerReady']=not failures;result['preservation']=preserve()
 result['supersededTests'].update({'http_320_installer':'http_322: version only','offline_320_installer':'offline_322: version only, same65components','fleet_preservation_320':'fleet_preservation_321: permit requested navigation/render/standby wrapping; preserve core helper bodies'})
 result['largeFileStress']=json.loads((ROOT/'tests/LARGE_GCODE_322.json').read_text());assert result['largeFileStress']['passed']
 result['browserVisualVerification']=json.loads((ROOT/'tests/BROWSER_322.json').read_text())
 result['limitations']=['Windows installation and physical printers are not available in this environment.','One historical relay case skips an absent external fixture; see captured output.','SACP/SDCP job-file download, U1 native LAN and Bambu native video remain unimplemented, as disclosed before this packaging request.','Thirty-session isolation uses mocked transports, not thirty live cameras.','The 66,656,516-byte original G-code was not supplied. Large-file coverage uses synthetic input exceeding the former two-million-segment ceiling. Physical print and iPhone memory limits remain unverified.']
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_2_TEST.json'}
 (ROOT/'VALIDACION_3_2_2_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Installer blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
