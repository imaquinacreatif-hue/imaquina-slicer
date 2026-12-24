"""Installer-only gate against the exact published3.2.0-dev source checkpoint."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='c78fd5c885d952e2da34895fe35e4089a91878c5598850dce91f3f41c72117d3'
ALLOWED=set(['AGENTS.md', 'FUNCIONES_APROBADAS_BASE_28.json', 'creator_checks.js', 'creator_inspection.js', 'dashboard.js', 'fleet_protocol_manifest.json', 'i18n.js', 'installer_translations.json', 'offline_manifest.json', 'packed_model.js', 'panel.css', 'panel.html', 'panel.js', 'parse_worker.js', 'pipeline.js', 'protocol_reference/creator_inspection.js', 'protocol_reference/i18n.js', 'protocol_reference/packed_model.js', 'protocol_reference/panel.css', 'protocol_reference/panel.html', 'protocol_reference/panel.js', 'protocol_reference/parse_worker.js', 'protocol_reference/pipeline.js', 'protocol_reference/supervisor_ui.js', 'protocol_reference/tool_changes.js', 'protocol_reference/translations.json', 'release_info.py', 'setup_windows.ps1', 'setup_worker.ps1', 'supervisor_ui.js', 'tool_changes.js', 'translations.json'])
ADDED=set(['LEEME_3_2_4_TEST.md', 'REGRESION_BASE_3_2_3_TEST.json', 'VALIDACION_3_2_4_TEST.json', 'packaging/package324_installer.py', 'release_gate_installer324.py', 'tests/LARGE_GCODE_324.json', 'tests/fixtures/base323test/panel.js', 'tests/test_cache_324.cjs', 'tests/test_fleet_preservation_324.py', 'tests/test_fleet_view_324.cjs', 'tests/test_gcode_wall_324.cjs', 'tests/test_http_324.py', 'tests/test_i18n_324.cjs', 'tests/test_offline_324.py', 'tests/test_scope_324.py', 'tests/test_ui_324.cjs', 'tests/test_workspace_324.cjs'])
ADDED.update(['model/spaghetti.onnx', 'offline/MicrosoftEdgeWebView2RuntimeInstallerX64.exe', 'offline/VC_redist.x64.exe', 'offline/dotnet48-offline.exe', 'offline/python-3.13.13-amd64.exe', 'offline/wheels/aiohappyeyeballs-2.7.1-py3-none-any.whl', 'offline/wheels/aiohttp-3.14.5-cp313-cp313-win_amd64.whl', 'offline/wheels/aioice-0.10.2-py3-none-any.whl', 'offline/wheels/aiortc-1.14.0-py3-none-any.whl', 'offline/wheels/aiosignal-1.4.0-py3-none-any.whl', 'offline/wheels/altgraph-0.17.5-py2.py3-none-any.whl', 'offline/wheels/annotated_types-0.8.0-py3-none-any.whl', 'offline/wheels/attrs-26.1.0-py3-none-any.whl', 'offline/wheels/av-16.1.0-cp313-cp313-win_amd64.whl', 'offline/wheels/bottle-0.13.4-py2.py3-none-any.whl', 'offline/wheels/certifi-2026.7.22-py3-none-any.whl', 'offline/wheels/cffi-2.1.1-cp313-cp313-win_amd64.whl', 'offline/wheels/charset_normalizer-3.5.2-cp313-cp313-win_amd64.whl', 'offline/wheels/clr_loader-0.3.1-py3-none-any.whl', 'offline/wheels/colorama-0.4.6-py2.py3-none-any.whl', 'offline/wheels/coloredlogs-15.0.1-py2.py3-none-any.whl', 'offline/wheels/cryptography-50.0.2-cp311-abi3-win_amd64.whl', 'offline/wheels/dnspython-2.9.0-py3-none-any.whl', 'offline/wheels/flashforge_python_api-1.6.0-py3-none-any.whl', 'offline/wheels/flatbuffers-25.12.19-py2.py3-none-any.whl', 'offline/wheels/frozenlist-1.8.0-cp313-cp313-win_amd64.whl', 'offline/wheels/google_crc32c-1.9.0-cp313-cp313-win_amd64.whl', 'offline/wheels/humanfriendly-10.0-py2.py3-none-any.whl', 'offline/wheels/idna-3.20-py3-none-any.whl', 'offline/wheels/ifaddr-0.2.0-py3-none-any.whl', 'offline/wheels/mpmath-1.3.0-py3-none-any.whl', 'offline/wheels/multidict-7.1.0-cp313-cp313-win_amd64.whl', 'offline/wheels/numpy-2.2.6-cp313-cp313-win_amd64.whl', 'offline/wheels/onnxruntime-1.23.2-cp313-cp313-win_amd64.whl', 'offline/wheels/opencv_python_headless-4.13.0.92-cp37-abi3-win_amd64.whl', 'offline/wheels/packaging-26.3-py3-none-any.whl', 'offline/wheels/paho_mqtt-2.1.0-py3-none-any.whl', 'offline/wheels/pefile-2024.8.26-py3-none-any.whl', 'offline/wheels/pillow-12.3.0-cp313-cp313-win_amd64.whl', 'offline/wheels/propcache-0.5.4-cp313-cp313-win_amd64.whl', 'offline/wheels/protobuf-7.36.2-cp310-abi3-win_amd64.whl', 'offline/wheels/proxy_tools-0.1.0-py3-none-any.whl', 'offline/wheels/pycparser-3.11-py3-none-any.whl', 'offline/wheels/pydantic-2.14.1-py3-none-any.whl', 'offline/wheels/pydantic_core-2.50.1-cp313-cp313-win_amd64.whl', 'offline/wheels/pyee-14.0.0-py3-none-any.whl', 'offline/wheels/pyinstaller-6.22.3-py3-none-win_amd64.whl', 'offline/wheels/pyinstaller_hooks_contrib-2026.8-py3-none-any.whl', 'offline/wheels/pylibsrtp-1.0.0-cp310-abi3-win_amd64.whl', 'offline/wheels/pyopenssl-26.4.0-py3-none-any.whl', 'offline/wheels/pyreadline3-3.5.6-py3-none-any.whl', 'offline/wheels/pythonnet-3.2.1-cp311.cp312.cp313.cp314.cp315-none-any.whl', 'offline/wheels/pywebview-6.2.1-py3-none-any.whl', 'offline/wheels/pywin32_ctypes-0.2.3-py3-none-any.whl', 'offline/wheels/qrcode-8.2-py3-none-any.whl', 'offline/wheels/requests-2.34.2-py3-none-any.whl', 'offline/wheels/setuptools-84.0.0-py3-none-any.whl', 'offline/wheels/sympy-1.14.0-py3-none-any.whl', 'offline/wheels/typing_extensions-4.16.0-py3-none-any.whl', 'offline/wheels/typing_inspection-0.4.4-py3-none-any.whl', 'offline/wheels/urllib3-2.8.0-py3-none-any.whl', 'offline/wheels/websocket_client-1.9.0-py3-none-any.whl', 'offline/wheels/yarl-1.25.1-cp313-cp313-win_amd64.whl', 'offline/wheels/zeroconf-0.151.5-cp313-cp313-win_amd64.whl', 'requirements-offline.lock'])
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);base=root/'REGRESION_BASE_3_2_3_TEST.json'
 if sha(base)!=BASE_PIN:raise ValueError('Published3.2.3-test source reference changed')
 old=json.loads(base.read_text())
 changed=[n for n,h in old.items() if not(root/n).is_file() or sha(root/n)!=h]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected=sorted((set(changed)-ALLOWED)|(set(added)-ADDED))
 for p in (root/'tests/fixtures/base323test').glob('*'):
  if sha(p)!=old[p.name]:unexpected.append('changed source fixture: '+p.name)
 if unexpected:raise ValueError('Out-of-scope changes: '+', '.join(unexpected))
 return dict(base='3.2.3-test',baseFiles=len(old),unchanged=len(old)-len(changed),changed=changed,added=added,historicalInputsUnmodified=sum(n.startswith('tests/') for n in old),passed=True)
def run():
 import release_gate as previous,release_gate_fleet as dev
 result=dict(version='3.2.4-test',base='3.2.3-test',passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineTestInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, already authorized in3.1.2; motion runtime unchanged','http_320':'http_320_installer, release identity assertion only','previous_release_311':'installer320.preserve, exact immediately preceding development ZIP','preservation_314':'installer320.preserve, no functional changes against development; historical tests retained','surgical_314':'fleet_preservation_320, retained old read/control/capture bodies','discovery_ui_313':'discovery_ui_320, retained FlashForge and pending semantics with native vendor credentials'})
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
  if name=='http_311':name='http_324'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*dev.TESTS,'offline_324','ender_321','surgical_322']:
  if name=='http_320':continue
  if name=='fleet_preservation_320':name='fleet_preservation_324'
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
 check('scope_324',[sys.executable,'tests/test_scope_324.py'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h];failures+=result['referenceMismatch']
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[x['path'] for x in offline if not (ROOT/x['path']).is_file() or sha(ROOT/x['path'])!=x['sha256']];failures+=result['offlineMismatch'];result['offlineComponentsVerified']=len(offline)
 resolution=json.loads((ROOT/'RESOLUCION_OFFLINE_3_2_0_TEST.json').read_text());assert resolution['lockSha256']==sha(ROOT/'requirements-offline.lock') and resolution['packagesResolved']==59
 result['offlineResolution']=resolution;result['failures']=failures;result['passed']=not failures;result['offlineTestInstallerReady']=not failures;result['preservation']=preserve()
 result['supersededTests'].update({'fleet_view_66':'fleet_view_324: only diagnostic destination injected; all original behavioral assertions retained','ui_323':'ui_324 + workspace_324 + scope_324: same notice/language checks, actual DOM relocation and resize tests, exact paint math preservation','fleet_preservation_323':'fleet_preservation_324: normalize only progress UI and tool destinations, keep backend and clock assertions'})
 result['supersededTests'].update({'gcode_wall_321':'gcode_wall_324: prior one-pass guard plus UI-only progress/diagnostic normalization; original head/geometry assertions retained','ui_322':'ui_323: normalize only requested one-pass guard; original control assertions retained','http_320_installer':'http_323: version only','offline_320_installer':'offline_323: version only, same65components','fleet_preservation_320':'fleet_preservation_323: retain prior assertions and normalize only the authorized one-pass guard'})
 result['largeFileStressReusedFrom']=None
 result['largeFileStress']=json.loads((ROOT/'tests/LARGE_GCODE_324.json').read_text());assert result['largeFileStress']['passed']
 result['browserVisualVerification']={'available':False,'method':'DOM reconciliation, real canvas dimensions, renderer and translation tests; no installed Chromium/WebView2/Safari for this UI.'}
 result['limitations']=['Windows installation and physical printers are not available in this environment.','One historical relay case skips an absent external fixture; see captured output.','SACP/SDCP job-file download, U1 native LAN and Bambu native video remain unimplemented, as disclosed before this packaging request.','Thirty-session isolation uses mocked transports, not thirty live cameras.','User telemetry confirms55.9MB/2,645,677moves parsed, startup blocked at0% and a four-layer lead with alternating recovery. Full exact G-code/XYZ history were not supplied. Sequence regression reproduces the actual dispatch path with controlled geometry, not a complete physical replay.']
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_4_TEST.json'}
 (ROOT/'VALIDACION_3_2_4_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Installer blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
