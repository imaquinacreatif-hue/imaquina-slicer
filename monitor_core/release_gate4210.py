"""Compare exact published429; execute inherited functional regressions and425 cases."""
from pathlib import Path
import ast,hashlib,json,os,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
ALLOWED={'protocol_reference/gcode_timing.js', 'setup_windows.ps1', 'AGENTS.md', 'setup_worker.ps1', 'gcode_timing.js', 'offline_manifest.json', 'FUNCIONES_APROBADAS_BASE_28.json', 'release_info.py', 'fleet_protocol_manifest.json'}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 scope=json.loads((ROOT/'SCOPE_4210.json').read_text());assert sha(ROOT/'REGRESION_BASE_4_2_9_TEST.json')==scope['checkpointSha256']
 base=json.loads((ROOT/'REGRESION_BASE_4_2_9_TEST.json').read_text());changed=sorted(n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h)
 assert not set(changed)-ALLOWED,changed
 assert changed==scope['authorizedChanges'],changed
 historical=[n for n in base if n.startswith(('tests/','release_gate','REGRESION_BASE_','VALIDACION_','packaging/'))];assert not set(changed)&set(historical)
 import verify_baseline;verify_baseline.verify()
 m=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())
 for n,h in m['assets'].items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert offline==json.loads((ROOT/'tests/fixtures/offline_base400.json').read_text())['files'];assert len(offline)==67
 for item in offline:assert (ROOT/item['path']).stat().st_size==item['bytes'] and sha(ROOT/item['path'])==item['sha256']
 # Explicitly freeze functions which may occur in otherwise modified UI/backend files.
 oldroot=ROOT.parent/'recovered4210/source/Imaquina_Print_4_2_9_Test'
 if oldroot.is_dir():
  for name in ('ff_read','read_one','control','fetch_job_gcode','save_gcode'):
   def body(root):return ast.dump(next(n for n in ast.parse((root/'bridge.py').read_text()).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name),include_attributes=False)
   assert body(ROOT)==body(oldroot),name
 return dict(previous='4.2.9-test',changed=changed,unchanged=len(base)-len(changed),historicalFilesUnmodified=len(historical),offlineComponentsVerified=67,stockBridgeFunctionsVerified=True,approvedClockPlannerPreserved=True)
def run():
 preservation=preserve();rows=[]
 commands=json.loads((ROOT/'tests/TEST_COMMANDS_424.json').read_text())
 commands=[(name,['tests/test_http_4210.py' if v=='tests/test_http_424.py' else v for v in args]) for name,args in commands]
 for name,args in [('discovery427',['node','tests/test_discovery427.cjs']),('discovery-styles427',['node','tests/test_discovery427_styles.cjs']),('bidirectional426',['python3','tests/test_bidirectional426.py']),('transition-wire426',['python3','tests/test_transition_wire426.py']),('connection-assistant425',['python3','tests/test_connection_assistant425.py']),('camera-ui425',['node','tests/test_camera_ui425.cjs']),('clean-start425',['python3','tests/test_clean_start425.py']),('moonraker-dom425',['node','tests/test_moonraker_dom425.cjs']),('wire423',['python3','tests/test_moonraker_wire423.py']),('materials424',['python3','tests/test_materials424.py']),('camera-fallback424',['python3','tests/test_camera_fallback424.py']),('accounting424',['python3','tests/test_accounting424.py'])]:commands.append((name,args))
 for name,args in [('commanded-wire428',['python3','tests/test_commanded_wire428.py']),('status428',['node','tests/test_status428.cjs']),('commanded428',['python3','tests/test_commanded428.py']),('playback428',['node','tests/test_playback4210.cjs']),('cache428',['node','tests/test_cache428.cjs']),('real-job428',['node','--max-old-space-size=6144','tests/test_real_job428.cjs'])]:commands.append((name,args))
 for name,args in [('continuity429',['node','tests/test_continuity429.cjs']),('real-continuity429',['node','--max-old-space-size=6144','tests/test_real_continuity429.cjs'])]:commands.append((name,args))
 for name,args in [('multitool4210',['node','tests/test_multitool4210.cjs']),('job4210',['node','--max-old-space-size=6144','tests/test_job4210.cjs'])]:commands.append((name,args))
 # Preserve each historical assertion; only the current HTTP version assertion changes.
 for name,args in commands:
  start=time.monotonic()
  try:
   p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,timeout=180)
   row=dict(test=name,args=args,passed=p.returncode==0,seconds=round(time.monotonic()-start,3),output=p.stdout+p.stderr)
  except subprocess.TimeoutExpired as e:row=dict(test=name,args=args,passed=False,seconds=180,output='Test timeout: '+str(e))
  rows.append(row);print('PASS' if row['passed'] else 'FAIL',name,flush=True)
 result=dict(version='4.2.10-test',previous='4.2.9-test',tests=rows,preservation=preservation,offlineComponentsVerified=67,physicalPrinterVerified=False,windowsInstallationVerified=False,browserVisualVerification=dict(passed=False,status='not-executed',reason='DOM behavior tested; no Windows WebView2 execution.'),limitations=['Actual73-layer3h41m job tested with controlled native observations; it is different from missing55-layer3h57m job. Physical identity remains unconfirmed. Ambiguous shared paths are deliberately rejected.','Smoothed commanded-reference playback adds visual buffering and never establishes physical execution latency. No camera changes: the report does not contain frame or reconnection history.','Commanded G-code targets are interpreter estimates, may precede physical execution and never confirm physical tool mapping. Missing object markers/multiple logical tools without explicit native mapping cannot use this channel.','Actual426 report and exact job reproduced; newly queried gcode_move/exclude_object values are controlled, not observed on hardware.','Grouping by IP is presentation of addresses; it never proves a shared physical printer or backend. Every native token and authorization check is preserved.','DOM/CSSOM and controlled HTTP/SQLite tests do not prove Windows/WebView2 rendering, physical firmware transitions, or universal compatibility.','Original and archived histories remain separate. No self-modifying unknown-error agent.'])
 result['failures']=[r['test'] for r in rows if not r['passed']];result['passed']=not result['failures'];result['offlineTestInstallerReady']=result['passed']
 excluded={'tests','packaging','offline','model','datos','__pycache__','dist','build'}
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v in excluded or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_4_2_10_TEST.json'}
 preserve();(ROOT/'VALIDACION_4_2_10_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print('Blocks:',len(rows),'Failures:',result['failures'],flush=True)
 return result
if __name__=='__main__':sys.exit(0 if run()['passed'] else 1)
