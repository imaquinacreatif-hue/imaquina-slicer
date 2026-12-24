"""Installer-only gate against the exact published3.2.0-dev source checkpoint."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='58754960d9276981bcf90f221a53200b7c72c3f9454db35b8d5c77c00129a4b1'
ALLOWED={'auto_gcode.py','fleet_runtime.py','supervisor.py','supervisor_ui.js','protocol_reference/supervisor_ui.js','fleet_protocol_manifest.json','ImaquinaPrint.spec','AGENTS.md','release_info.py','setup_windows.ps1','setup_worker.ps1','installer_translations.json','offline_manifest.json','FUNCIONES_APROBADAS_BASE_28.json'}
ADDED={'fleet_resilience.py','REGRESION_BASE_3_2_7_TEST.json','LEEME_3_2_8_TEST.md','AUDITORIA_MULTIMARCA_3_2_8.md','VALIDACION_3_2_8_TEST.json','release_gate_installer328.py','packaging/package328_installer.py','tests/test_scope_328.py','tests/test_http_328.py','tests/test_offline_328.py','tests/test_file_queue_328.py','tests/test_fleet_resilience_328.py','tests/test_bambu_recovery_328.py','tests/test_resilience_ui_328.cjs','tests/test_fleet_preservation_328.py'}
ADDED.update('tests/fixtures/base327test/'+n for n in ('auto_gcode.py','fleet_runtime.py','supervisor.py','supervisor_ui.js'))
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);base=root/'REGRESION_BASE_3_2_7_TEST.json'
 if sha(base)!=BASE_PIN:raise ValueError('Published3.2.3-test source reference changed')
 old=json.loads(base.read_text())
 changed=[n for n,h in old.items() if not(root/n).is_file() or sha(root/n)!=h]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 offline={x['path'] for x in json.loads((root/'offline_manifest.json').read_text())['files']}
 unexpected=sorted((set(changed)-ALLOWED)|(set(added)-ADDED-offline))
 for p in (root/'tests/fixtures/base327test').glob('*'):
  if sha(p)!=old[p.name]:unexpected.append('changed source fixture: '+p.name)
 if unexpected:raise ValueError('Out-of-scope changes: '+', '.join(unexpected))
 return dict(base='3.2.7-test',baseFiles=len(old),unchanged=len(old)-len(changed),changed=changed,added=added,historicalInputsUnmodified=sum(n.startswith('tests/') for n in old),passed=True)
def run():
 import release_gate as previous,release_gate_fleet as dev
 result=dict(version='3.2.8-test',base='3.2.7-test',passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineTestInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, already authorized in3.1.2; motion runtime unchanged','http_320':'http_320_installer, release identity assertion only','previous_release_311':'installer320.preserve, exact immediately preceding development ZIP','preservation_314':'installer320.preserve, no functional changes against development; historical tests retained','surgical_314':'fleet_preservation_320, retained old read/control/capture bodies','discovery_ui_313':'discovery_ui_320, retained FlashForge and pending semantics with native vendor credentials'})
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
  if name=='fleet_view_66':name='fleet_view_324'
  check(name,['node','tests/test_'+name+'.cjs'])
 for name in previous.PY_TESTS:
  if name=='previous_release_311':continue
  if name=='http_311':name='http_328'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*dev.TESTS,'offline_328','ender_321','surgical_322']:
  if name=='http_320':continue
  if name=='fleet_preservation_320':name='fleet_preservation_328'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('gcode_wall_324',['node','tests/test_gcode_wall_324.cjs'])
 check('large_gcode_322',['node','tests/test_large_gcode_322.cjs'])
 check('worker_322',['node','tests/test_worker_322.cjs'])
 check('compact_retry_322',['node','tests/test_compact_retry_322.cjs'])
 check('ui_324',['node','tests/test_ui_324.cjs'])
 check('sync_323',['node','tests/test_sync_323.cjs'])
 check('discovery_ui_320',['node','tests/test_discovery_ui_320.cjs'])
 for name in ['workspace_324','i18n_324','cache_324']:
  check(name,['node','tests/test_'+name+'.cjs'])
 check('scope_328',[sys.executable,'tests/test_scope_328.py'])
 check('ad5x_preview_327',[sys.executable,'tests/test_ad5x_preview_327.py'])
 check('reconnect_326',[sys.executable,'tests/test_reconnect_326.py'])
 for name in ('fleet_resilience_328','file_queue_328','bambu_recovery_328'):
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('resilience_ui_328',['node','tests/test_resilience_ui_328.cjs'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h];failures+=result['referenceMismatch']
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[x['path'] for x in offline if not (ROOT/x['path']).is_file() or sha(ROOT/x['path'])!=x['sha256']];failures+=result['offlineMismatch'];result['offlineComponentsVerified']=len(offline)
 resolution=json.loads((ROOT/'RESOLUCION_OFFLINE_3_2_0_TEST.json').read_text());assert resolution['lockSha256']==sha(ROOT/'requirements-offline.lock') and resolution['packagesResolved']==59
 result['offlineResolution']=resolution;result['failures']=failures;result['passed']=not failures;result['offlineTestInstallerReady']=not failures;result['preservation']=preserve()
 result['supersededTests'].update({'scope_326':'scope_327: exact3.2.6 baseline; only creator_gcode native AD5X thumbnail selection changes'})
 result['supersededTests'].update({'fleet_preservation_324':'fleet_preservation_326: remove exactly the authorized authentication rejection guard before all original comparisons','scope_324':'scope_326: exact base3.2.5, all unrelated bytes frozen, bridge differs only by explicit auth guard'})
 result['supersededTests'].update({'fleet_view_66':'fleet_view_324: only diagnostic destination injected; all original behavioral assertions retained','ui_323':'ui_324 + workspace_324 + scope_324: same notice/language checks, actual DOM relocation and resize tests, exact paint math preservation','fleet_preservation_323':'fleet_preservation_324: normalize only progress UI and tool destinations, keep backend and clock assertions'})
 result['supersededTests'].update({'gcode_wall_321':'gcode_wall_324: prior one-pass guard plus UI-only progress/diagnostic normalization; original head/geometry assertions retained','ui_322':'ui_323: normalize only requested one-pass guard; original control assertions retained','http_320_installer':'http_323: version only','offline_320_installer':'offline_323: version only, same65components','fleet_preservation_320':'fleet_preservation_323: retain prior assertions and normalize only the authorized one-pass guard'})
 result['supersededTests']['fleet_preservation_326']='fleet_preservation_328: all previous assertions retained; normalize only the explicitly authorized worker replacement, whose exact entry point and original acquire are separately pinned by scope328.'
 result['largeFileStressReusedFrom']='3.2.4: parser/worker/model/timing/storage unchanged byte for byte in3.2.6; equivalence and Worker regressions rerun.'
 result['largeFileStress']=json.loads((ROOT/'tests/LARGE_GCODE_324.json').read_text());assert result['largeFileStress']['passed']
 result['browserVisualVerification']={'available':False,'method':'DOM reconciliation, real canvas dimensions, renderer and translation tests; no installed Chromium/WebView2/Safari for this UI.'}
 result['limitations']=['Windows installation and physical printers are not available in this environment.','One historical relay case skips an absent external fixture; see captured output.','SACP/SDCP job-file download, U1 native LAN and Bambu native video remain unimplemented, as disclosed before this packaging request.','Thirty-session isolation uses mocked transports, not thirty live cameras.','AD5X report confirms two85-layer candidates rejected by thumbnail identity and an exact-name PNG discarded in favor of a current BMP. The provided PNG is tested with synthetic G-code and a controlled differing BMP; actual local candidate G-code and actual BMP bytes were not supplied. Physical recovery remains unverified.']
 result['limitations'].append('New resilience contracts cover eight protocols and 30 simulated jobs; Bambu MQTT callbacks and SACP socket/SDCP simulator/Prusa HTTP tests are not physical printer certification. Session repairs only reset existing Bambu/SACP/SDCP sessions; HTTP and FlashForge retain their existing recovery. No new protocol or file-download endpoint is invented. Three blocked file acquisitions can occupy all three slots until native bounded I/O returns.')
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_8_TEST.json'}
 (ROOT/'VALIDACION_3_2_8_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Installer blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
