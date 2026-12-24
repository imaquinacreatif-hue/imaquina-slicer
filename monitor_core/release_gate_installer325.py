from pathlib import Path
import hashlib,json,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
BASE_PIN='100ebefc73b92014a7720fd7bf1a85f614145fe4853d9e7d75fc3de4d281cc27'
ALLOWED=set(['AGENTS.md', 'release_info.py', 'setup_windows.ps1', 'FUNCIONES_APROBADAS_BASE_28.json', 'setup_worker.ps1', 'installer_translations.json', 'fleet_protocol_manifest.json', 'translations.json', 'offline_manifest.json', 'protocol_reference/translations.json'])
ADDED=set(['REGRESION_BASE_3_2_4_TEST.json', 'LEEME_3_2_5_TEST.md', 'tests/test_http_325.py', 'tests/test_offline_325.py', 'tests/test_screenshot_translations_325.cjs', 'packaging/package325_installer.py', 'release_gate_installer325.py', 'VALIDACION_3_2_5_TEST.json'])
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve():
 assert sha(ROOT/'REGRESION_BASE_3_2_4_TEST.json')==BASE_PIN
 old=json.loads((ROOT/'REGRESION_BASE_3_2_4_TEST.json').read_text())
 changed=[n for n,h in old.items() if not(ROOT/n).is_file() or sha(ROOT/n)!=h]
 added=[str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and str(p.relative_to(ROOT)) not in old and not any(n.startswith('.') or n=='__pycache__' for n in p.relative_to(ROOT).parts)]
 assert not(set(changed)-ALLOWED),changed
 assert not(set(added)-ADDED),added
 frozen=[n for n in old if n.endswith(('.js','.html','.css','.py')) and not n.startswith(('tests/','packaging/')) and n!='release_info.py']
 assert all(sha(ROOT/n)==old[n] for n in frozen)
 assert all(sha(ROOT/n)==h for n,h in old.items() if n.startswith('tests/'))
 previous=json.loads((ROOT/'VALIDACION_3_2_4_TEST.json').read_text());assert previous['passed'] and len(previous['tests'])==99 and old['VALIDACION_3_2_4_TEST.json']==sha(ROOT/'VALIDACION_3_2_4_TEST.json')
 return dict(base='3.2.4-test',passed=True,baseFiles=len(old),changed=changed,unchanged=len(old)-len(changed),frozenCodeFiles=len(frozen),historicalTestsUnchanged=True,previous99BlocksReused=True)
def run():
 result=dict(version='3.2.5-test',base='3.2.4-test',passed=False,offlineTestInstallerReady=False,windowsInstallationVerified=False,physicalPrinterVerified=False,preservation=preserve(),tests=[],previousRegression={'version':'3.2.4-test','blocks':99,'rerun':False,'reason':'All runtime JavaScript, HTML, CSS and functional Python remain byte-identical; only translations and version metadata changed.'})
 checks=[('approved_baseline',[sys.executable,'verify_baseline.py']),('screenshots_325',['node','tests/test_screenshot_translations_325.cjs']),('i18n_v3',['node','tests/test_i18n_v3.cjs']),('i18n_324',['node','tests/test_i18n_324.cjs']),('workspace_324',['node','tests/test_workspace_324.cjs']),('cache_324',['node','tests/test_cache_324.cjs']),('http_325',[sys.executable,'tests/test_http_325.py']),('offline_325',[sys.executable,'tests/test_offline_325.py'])]
 for name,args in checks:
  start=time.monotonic();p=subprocess.run(args,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
  result['tests'].append(dict(test=name,passed=p.returncode==0,seconds=round(time.monotonic()-start,3),output=p.stdout));print(('PASS ' if p.returncode==0 else 'FAIL ')+name,flush=True)
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets'];result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h]
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[v['path'] for v in offline if sha(ROOT/v['path'])!=v['sha256'] or (ROOT/v['path']).stat().st_size!=v['bytes']];assert len(offline)==65
 result['offlineComponentsVerified']=65;result['preservation']=preserve();result['passed']=all(t['passed'] for t in result['tests']) and not result['referenceMismatch'] and not result['offlineMismatch'];result['offlineTestInstallerReady']=result['passed']
 result['limitations']=['No Windows installation, WebView2/Safari visual or physical printer execution in this environment.','Native firmware messages, printer names and file contents are preserved; only app-owned labels are localized.']
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(n.startswith('.') or n=='__pycache__' for n in p.relative_to(ROOT).parts) and p.name!='VALIDACION_3_2_5_TEST.json'}
 (ROOT/'VALIDACION_3_2_5_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if not result['passed']:raise SystemExit('Installer blocked')
 return result
if __name__=='__main__':run()
