"""Development regression gate. This does not authorize an offline installer."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
BASE_PIN='7fd4b2f27b6bbc7e43daf0a935131da4dd969e7f4dbb149b6d180fda9227acdd'
ALLOWED=set('AGENTS.md FUNCIONES_APROBADAS_BASE_28.json ImaquinaPrint.spec auto_gcode.py bridge.py connection_setup.py dashboard.css dashboard.js fleet_protocol.py fleet_protocol_manifest.json panel.html panel.js printer-catalog.json printer_discovery.js protocol_reference/panel.html protocol_reference/panel.js release_info.py requirements-desktop.txt requirements-offline.lock requirements.txt vision.py translations.json protocol_reference/translations.json'.split())
ADDED=set('fleet_discovery.py fleet_prusa.py fleet_creality.py fleet_sdcp.py fleet_bgcode.py fleet_transport.py fleet_bambu.py fleet_sacp.py fleet_runtime.py REGRESION_MULTIMARCA_BASE_3_1_4.json release_gate_fleet.py VALIDACION_3_2_0_DEV.json ESTADO_MULTIMARCA_3_2_0_DEV.md CONTINUAR_MULTIMARCA_3_2_0_DEV.md CONECTORES_3_2_0_DEV.json assets/certs/bambu-printer.pem'.split())
TESTS='fleet_discovery_320 fleet_preservation_320 fleet_connectors_320 fleet_sessions_320 http_320 prusalink_http_320 bgcode_320 fleet_wire_320'.split()
ADDED.update('tests/test_'+n+'.py' for n in TESTS);ADDED.add('tests/test_discovery_ui_320.cjs')
ADDED.update('tests/fixtures/base314/'+n for n in ('panel.js','vision.py','bridge.py','connection_setup.py','auto_gcode.py','fleet_protocol.py'))
ADDED.update('tests/fixtures/bgcode_prusa/'+n for n in ('mini_cube_b.bgcode','mini_cube_ps2.8.1.bgcode','mini_cube_b_ref.gcode','mini_cube_ps2.8.1_ref.gcode','LICENSE','SOURCE.json'))
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);base=root/'REGRESION_MULTIMARCA_BASE_3_1_4.json'
 if sha(base)!=BASE_PIN:raise ValueError('Changed immutable V3.1.4 comparison')
 old=json.loads(base.read_text())['files']
 changed=[n for n,h in old.items() if not (root/n).is_file() or sha(root/n)!=h]
 added=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(root).parts) and str(p.relative_to(root)) not in old]
 unexpected=sorted((set(changed)-ALLOWED)|(set(added)-ADDED))
 if unexpected:raise ValueError('Out-of-scope changes: '+', '.join(unexpected))
 return dict(base='3.1.4',baseFiles=len(old),unchanged=len(old)-len(changed),changed=changed,added=added,historicalTestsUnmodified=sum(n.startswith('tests/') for n in old),passed=True)
def run():
 import release_gate as previous
 result=dict(version='3.2.0-dev',developmentCheckpoint=True,passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, as authorized in V3.1.2; unchanged motion runtime','http_314':'http_320, development version assertion only','surgical_314':'fleet_preservation_320; verify original function bodies behind new connector dispatch','preservation_314':'release_gate_fleet.preserve; exact currently preceding source ZIP','discovery_ui_313':'discovery_ui_320; new vendor credentials, same FlashForge and pending semantics'})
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
  if name=='http_311':name='http_320'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*TESTS]:
  if name=='http_320':continue
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('discovery_ui_320',['node','tests/test_discovery_ui_320.cjs'])
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 result['referenceMismatch']=[n for n,h in manifest['assets'].items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h]
 failures+=result['referenceMismatch'];result['failures']=failures;result['passed']=not failures;result['preservation']=preserve()
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(x=='__pycache__' or x.startswith('.') for x in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_0_DEV.json'}
 (ROOT/'VALIDACION_3_2_0_DEV.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Development validation failed: '+', '.join(failures))
 return result
if __name__=='__main__':run()
