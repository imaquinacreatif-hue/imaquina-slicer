"""Exact411 predecessor + approved400 engine, narrowly authorized420 work."""
from pathlib import Path
import hashlib,json,subprocess,sys,time,os
ROOT=Path(__file__).resolve().parent
ALLOWED=set(json.loads((ROOT/'SCOPE_422.json').read_text())['allowedChanged'])
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def preserve(root=ROOT):
 root=Path(root);scope=json.loads((root/'SCOPE_422.json').read_text());checkpoint=root/'REGRESION_BASE_4_2_1_TEST.json';assert sha(checkpoint)==scope['checkpointSha256']
 base=json.loads(checkpoint.read_text());changed=[n for n,h in base.items() if not(root/n).is_file() or sha(root/n)!=h];assert not set(changed)-ALLOWED,changed
 historical=[n for n in base if n.startswith(('tests/','release_gate','REGRESION_BASE_','VALIDACION_','packaging/'))];assert not set(changed)&set(historical),'Historical input modified'
 assert json.loads((root/'offline_manifest.json').read_text())['files']==json.loads((root/'tests/fixtures/offline_base400.json').read_text())['files']
 for n in ['models.js','video_recording.py','recording_ui.js','bridge.py','desktop.py','desktop_audio.py','panel.js']:assert sha(root/'tests/fixtures/base421_recording'/n)==base[n]
 return dict(base='4.0.0-test',previous='4.2.1-test',passed=True,changed=changed,unchanged=len(base)-len(changed),historicalInputsUnmodified=len(historical),clocksExactly421=True)
def run():
 import release_gate as previous,release_gate_fleet as dev
 result=dict(version='4.2.2-test',base='4.0.0-test',passed=False,physicalPrinterVerified=False,windowsInstallationVerified=False,offlineTestInstallerReady=False,tests=[],preservation=preserve(),supersededTests={'supervised_motion_v3':'clock_regression_312, already authorized in3.1.2; motion runtime unchanged','http_320':'http_320_installer, release identity assertion only','previous_release_311':'installer320.preserve, exact immediately preceding development ZIP','preservation_314':'installer320.preserve, no functional changes against development; historical tests retained','surgical_314':'fleet_preservation_320, retained old read/control/capture bodies','discovery_ui_313':'discovery_ui_320, retained FlashForge and pending semantics with native vendor credentials'})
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
  if name in ('previous_release_311','reception_recovery_47'):continue
  if name=='http_311':name='http_422'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 for name in ['creality_monitor_314','multibrand_313','flashforge_discovery_313',*dev.TESTS,'offline_422','ender_321','surgical_3216']:
  if name=='http_320':continue
  if name=='fleet_preservation_320':name='fleet_preservation_422'
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('recovery_scan_3218',[sys.executable,'tests/test_recovery_scan_3218.py'])
 check('scan_status_3218',['node','tests/test_scan_status_3218.cjs'])
 check('part_motion_3217',[sys.executable,'tests/test_part_motion_3217.py'])
 check('large_identity_3216',[sys.executable,'tests/test_large_identity_3216.py'])
 check('large_storage_3216',['node','tests/test_large_storage_3216.cjs'])
 check('large_transport_3216',[sys.executable,'tests/test_large_transport_3216.py'])
 check('source_worker_3216',['node','tests/test_source_worker_3216.cjs'])
 check('file_status_3216',['node','tests/test_file_status_3216.cjs'])
 check('gcode_wall_3213',['node','tests/test_gcode_wall_3213.cjs'])
 check('large_gcode_322',['node','tests/test_large_gcode_322.cjs'])
 check('worker_322',['node','tests/test_worker_322.cjs'])
 check('compact_retry_322',['node','tests/test_compact_retry_322.cjs'])
 check('ui_324',['node','tests/test_ui_324.cjs'])
 check('sync_323',['node','tests/test_sync_323.cjs'])
 check('discovery_ui_320',['node','tests/test_discovery_ui_320.cjs'])
 for name in ['workspace_324','i18n_324','cache_324']:
  check(name,['node','tests/test_'+name+'.cjs'])
 check('real_thumbnail_3211',[sys.executable,'tests/test_real_thumbnail_3211.py'])
 check('render_budget_3216',['node','tests/test_render_budget_3216.cjs'])
 check('head_assignment_3215',['node','tests/test_head_assignment_3215.cjs'])
 check('agent_preservation_421',['node','tests/test_agent_preservation_421.cjs'])
 check('animation_audit_3213',[sys.executable,'tests/test_animation_audit_3213.py'])
 check('scope_422',[sys.executable,'tests/test_scope422.py'])
 check('recovery_420',[sys.executable,'tests/test_recovery_420.py'])
 check('reception_acquisition_47',[sys.executable,'-m','unittest','discover','-s','tests','-p','test_reception_acquisition_411.py'])
 check('progress_410',['node','tests/test_progress410.cjs'])
 check('notices_421',['node','tests/test_notices421.cjs'])
 check('heads_422',['node','tests/test_heads422.cjs'])
 check('heads_421',['node','tests/test_heads421.cjs'])
 check('file_cache_420',['node','tests/test_fast_storage420.cjs'])
 check('sync_421',['node','tests/test_sync421.cjs'])
 check('source_cache_isolation_420',['node','tests/test_source_cache420.cjs'])
 check('video_http_422',[sys.executable,'tests/test_video_http422.py'])
 check('destinations_422',[sys.executable,'tests/test_destinations422.py'])
 check('scan_content_420',[sys.executable,'tests/test_scan_content420.py'])
 check('browser_420',['node','tests/test_browser422.cjs'])
 # Prior Chrome156 visual suite retained: no HTML/JS/CSS changes in4.1.1.
 check('neural_400',[sys.executable,'tests/test_neural400.py'])
 check('neural_context_400',[sys.executable,'tests/test_neural_context400.py'])
 check('neural_ui_400',['node','tests/test_neural400.cjs'])
 check('motion_failure_420',['node','tests/test_motion_failure421.cjs'])
 check('feedback_3214',[sys.executable,'tests/test_feedback_3214.py'])
 check('calibration_guide_3214',['node','tests/test_calibration_guide_3214.cjs'])
 check('native_preview_329',[sys.executable,'tests/test_native_preview_329.py'])
 check('reconnect_326',[sys.executable,'tests/test_reconnect_326.py'])
 for name in ('fleet_resilience_328','file_queue_329','bambu_recovery_328'):
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('resilience_ui_328',['node','tests/test_resilience_ui_328.cjs'])
 for name in ('brand_queue_329','recovery_diagnosis_329'):
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('scan_activity_329',['node','tests/test_scan_activity_329.cjs'])
 for name in ('recovery_engine_3210','recovery_fleet_3210'):
  check(name,[sys.executable,'tests/test_'+name+'.py'])
 check('recovery_ui_3210',['node','tests/test_recovery_ui_3210.cjs'])
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 result['referenceMismatch']=[n for n,h in assets.items() if sha(ROOT/n)!=h or sha(ROOT/'protocol_reference'/n)!=h];failures+=result['referenceMismatch']
 offline=json.loads((ROOT/'offline_manifest.json').read_text())['files'];result['offlineMismatch']=[x['path'] for x in offline if not (ROOT/x['path']).is_file() or sha(ROOT/x['path'])!=x['sha256']];failures+=result['offlineMismatch'];result['offlineComponentsVerified']=len(offline)
 resolution=json.loads((ROOT/'RESOLUCION_OFFLINE_3_2_0_TEST.json').read_text());assert resolution['lockSha256']==sha(ROOT/'requirements-offline.lock') and resolution['packagesResolved']==59
 result['offlineResolution']=resolution;result['failures']=failures;result['passed']=not failures;result['offlineTestInstallerReady']=not failures;result['preservation']=preserve()
 result['supersededTests'].update({'scope_326':'scope_327: exact3.2.6 baseline; only creator_gcode native AD5X thumbnail selection changes'})
 result['supersededTests'].update({'fleet_preservation_324':'fleet_preservation_326: remove exactly the authorized authentication rejection guard before all original comparisons','scope_324':'scope_326: exact base3.2.5, all unrelated bytes frozen, bridge differs only by explicit auth guard'})
 result['supersededTests'].update({'fleet_view_66':'fleet_view_324: only diagnostic destination injected; all original behavioral assertions retained','ui_323':'ui_324 + workspace_324 + scope_324: same notice/language checks, actual DOM relocation and resize tests, exact paint math preservation','fleet_preservation_323':'fleet_preservation_324: normalize only progress UI and tool destinations, keep backend and clock assertions'})
 result['supersededTests'].update({'gcode_wall_321':'gcode_wall_3213: prior one-pass guard plus UI-only progress/diagnostic normalization; original head/geometry assertions retained','ui_322':'ui_323: normalize only requested one-pass guard; original control assertions retained','http_320_installer':'http_323: version only','offline_320_installer':'offline_323: version only, same65components','fleet_preservation_320':'fleet_preservation_323: retain prior assertions and normalize only the authorized one-pass guard'})
 result['supersededTests']['fleet_preservation_326']='fleet_preservation_329: all previous assertions retained; normalize only the explicitly authorized worker replacement, whose exact entry point and original acquire are separately pinned by scope328.'
 result['largeFileStressReusedFrom']='3.2.4: parser/worker/model/timing/storage unchanged byte for byte in3.2.6; equivalence and Worker regressions rerun.'
 result['largeFileStress']=json.loads((ROOT/'tests/LARGE_GCODE_324.json').read_text());assert result['largeFileStress']['passed']
 result['browserVisualVerification']={'available':False,'method':'DOM reconciliation, real canvas dimensions, renderer and translation tests; no installed Chromium/WebView2/Safari for this UI.'}
 result['limitations']=['Windows installation and physical printers are not available in this environment.','One historical relay case skips an absent external fixture; see captured output.','SACP/SDCP job-file download, U1 native LAN and Bambu native video remain unimplemented, as disclosed before this packaging request.','Thirty-session isolation uses mocked transports, not thirty live cameras.','AD5X report confirms two85-layer candidates rejected by thumbnail identity and an exact-name PNG discarded in favor of a current BMP. The provided PNG is tested with synthetic G-code and a controlled differing BMP; actual local candidate G-code and actual BMP bytes were not supplied. Physical recovery remains unverified.']
 result['limitations'].append('New resilience contracts cover eight protocols and 30 simulated jobs; Bambu MQTT callbacks and SACP socket/SDCP simulator/Prusa HTTP tests are not physical printer certification. Session repairs only reset existing Bambu/SACP/SDCP sessions; HTTP and FlashForge retain their existing recovery. No new protocol or file-download endpoint is invented. Three blocked file acquisitions can occupy all three slots until native bounded I/O returns.')
 result['supersededTests'].update({'native_preview_327':'native_preview_329: original AD5X guards retained; C5P PID41 now explicitly authorized for the same exact-name native PNG supplement; empty images rejected.','file_queue_328':'file_queue_329 + brand_queue_329: three slots per dynamically registered brand instead of three global slots.','scope_328':'scope_3213: exact preceding328 source, only approved recovery/brand queue/scan activity and associated diagnostic labels.'})
 result['limitations'].append('Current C5P report proves missing G-code after five retries with92layers, but contains neither actual local candidate bytes nor native preview bytes. C5P matching test uses real reported metadata with controlled G-code and thumbnail, not a physical reproduction. Twenty-brand test uses arbitrary brand names and mocked acquisition, not twenty native brand protocols.')
 result['limitations'].append('Recovery is a local deterministic planner for implemented cases, not an LLM that edits software. Tests use temporary real files, a local HTTP advertised download and controlled sources; exact C5P failing file/thumbnail bytes are still unavailable. A successful file verification does not certify physical synchronization or detection. Viewer repair retries one failed exact-context browser, not healthy animations. No remote code-update service is added; bundled reference repair remains available.')
 result['supersededTests']['scope_329']='scope_3213: exact329 freeze, only recovery hooks and packaged diagnostic UI/metadata allowed; parser/control/camera/AI and three-per-brand queue unchanged.'
 result['limitations'].append('3213 supersedes earlier unavailable-C5P-evidence limitations: real92-layer file and native PNGs now reproduce the prior rejection and corrected binding offline. Physical execution/Windows installation remain unverified.')
 result['limitations'].append('3213: current85-layer tool-change report supplies telemetry, colours and335s counter-anchor evidence, not its full14.4MB toolpath. New-head profile tests are controlled2/4/5/8-head contracts, not physical brand certification. Native head-material binding and fresh selector/thermal evidence are required; unknown/duplicate/contradictory assignments remain pending. The local deterministic agent adjusts viewer assignment/thermal barriers only, does not rewrite firmware/protocols or guarantee physical synchrony. Terminal audit is context-validated client evidence, not proof of executed motion.')
 result['supersededTests']['fleet_preservation_3213']='fleet_preservation_3214: normalize only frozen explicit feedback/UI blocks against exact3213, then retain all original assertions. Scope3214 separately freezes unrelated runtime, G-code, ONNX inference and controls.'
 result['limitations'].append('3214: no empty-bed reference pixels or full camera sequence were supplied for the current alert. Logo/shadow and visual feedback tests use controlled images, not a measured physical false-positive rate. Appearance memory is deterministic, job/revision/calibration-scoped, not model training. No replacement neural model was installed. Windows and physical camera validation remain pending.')
 result['supersededTests'].update({'scope_3214':'scope_3215: exact3214 plus frozen authorized motion patches; all prior detection/calibration/camera/backend files identical','fleet_preservation_3214':'fleet_preservation_3215: normalize only frozen motion blocks before all original assertions','head_assignment_3213':'head_assignment_3215: preserve all old colour/selector/staleness/phase contracts except identity-alone M109 hold; native selected ready heater no longer waits on colour, real low temperature still waits'})
 result['limitations'].append('3215: exact3214 report colours/thermals reproduce old dark-blue-to-black contradiction and verify hue-based correspondence offline. Actual19MB toolpath and complete camera recording were not supplied; layer-envelope recovery uses controlled ranges and retains physicalSynchronizationVerified=false. It never claims XYZ alignment and refuses any crossed M109/tool-change/purge/dwell. No physical printer or Windows run is available.')
 result['largeFileBenchmark']=json.loads((ROOT/'tests/REAL_GCODE_3216.json').read_text())
 result['largeBackendBenchmark']=json.loads((ROOT/'tests/REAL_BACKEND_3216.json').read_text())
 result['limitations'].append('3216: actual276578263-byte file parsed403layers in596s at4349MiB peakRSS; no guarantee of equal time or enoughRAM on otherPCs. No physical current-thumbnail bytes supplied; automatic identity remains guarded. Calibration, neural model, motion clock and controls remain315. Worker transport uses URL and lossless columns; no large parsed-model cache.')
 result['supersededTests'].update({'scope_3215':'scope_3216 freezes exact315; only bounded storage/file/UI changes allowed','fleet_preservation_3215':'fleet_preservation_3216 normalizes explicit316 blocks before original assertions','render_budget_3213':'render_budget_3216 retains actualAD5X pixel parity; parser storage now verified separately','agent_preservation_3213':'agent_preservation_421 retains live clock/agent controls; only lossless planning iteration permitted'})
 result['secondaryDetector']={'engine':'temporal-bed-material-tracker','neuralModel':False,'independentWorker':True,'existingIncidentClockSeconds':15,'actualLayer2FailureReproduced':False,'earlyFileBenchmark':json.loads((ROOT/'tests/EARLY_GCODE_3217.json').read_text())}
 result['limitations'].append('3217: no video/still supplied for reported detachment. Fourteen controlled sequence/JPEG/context/dispatch tests do not measure physical recall/false-positive rate. Second channel is deterministic temporal vision, NOT a second trained neural model. Requires observed visible deposits and current calibrated job context; unchanged camera latency still applies. Spaghetti weights/thresholds/worker and motion clocks unchanged.')
 result['supersededTests'].update({'scope_3216':'scope_3217 freezes exact3216; only requested temporal channel and early memory allowed','fleet_preservation_3216':'fleet_preservation_3217 normalizes added diagnostic snapshot fields only, then all original assertions'})
 result['supersededTests']['scope_3217']='scope_3218 freezes exact3217; only acquisition scan, progress labels and metadata allowed. IA/camera/clock/controls intact.'
 result['limitations'].append('3218: screenshot confirms scan-budget only. Deterministic clock tests reproduce3217 repeated first-file processing and3218 continuation/late ambiguity refusal; actual276MB test retains simulated native preview. No physical current-session source inventory or Windows execution available. Metadata cache is process-local, not an arbitrary code-repair system.')
 result['neuralModel2']=json.loads((ROOT/'model/failures_yolov8n.json').read_text())
 result['realNeuralEvaluation']=dict(images=64,meanInferenceMs=json.loads((ROOT/'tests/EVALUACION_NEURONAL_400.json').read_text())['meanInferenceMs'],fieldAccuracyMeasured=False,trainingOverlapUnknown=True)
 result['supersededTests'].update({'scope_3218':'scope_400: exact3218 freeze plus only authorized network2 hooks; original Gcode/camera/control/native inference/temporal pipeline unchanged','http_3218':'http_400: version only plus independent authenticated new-model settings endpoint','offline_3218':'offline_400: original65components plus2model2files; original62vendor files kept','fleet_preservation_3217':'fleet_preservation_400: removes only exact additional snapshot fields before all original assertions'})
 result['limitations'].append('V4: second real pretrained7class ONNX with AGPL source/weights included, not trained by us.64publicimage inference and controlled context tests are not physical detachment reproduction or field recall/false-positive measurements. Public test split overlap with upstream training is unknown; not all fault classes have licensed annotated examples here. The second model still misses some failures and produces false suspicions; confirmations need current calibrated geometry/3freshimages. Image rates/camera latency, occlusion and invisible defects remain limits. No new Gcode/camera/clock fixes are claimed. Thirty-camera throughput has not been physically measured.')
 result['supersededTests'].update({'scope_400':'scope_410 freezes exact published4.0, all backend/clock/renderer/IA files and every byte of original dashboard JS/CSS prefix; only visual extension and release metadata allowed','http_400':'http_410: version assertion only; same authentication/setting tests','offline_400':'offline_410: version assertion only; all67components exactly unchanged'})
 result['browserVisualVerification']=json.loads((ROOT/'tests/UI_BROWSER_422.json').read_text())
 result['userApprovals']={'gcodeV4':True,'reportedByUser':'29oct2026','newPhysicalVerification':False}
 result['limitations'].append('4.1 changes presentation only, not a new IA accuracy or synchronization claim. Real Chrome156 UI tests use controlled3printer native readings and actual100layer Gcode files, not physical machines or WindowsWebView2/Safari. CSS glass/depth is a flat-screen holographic visual style, not a free-space hologram. Native progress can differ from simulator position; fallback layer ratio is explicitly estimated and stale/missing readings are not live progress. All67offlinecomponents, renderer/geometry/clock/IA/camera/controls remain byte-identical to4.0. Video and programming-agent work is deferred.')
 result['limitations'].append('4.1.1: pending scan slices continue before recapture/backoff; LAN heartbeat concurrent with single drain; no implicit stopped-helper elevation. Controlled15source matcher and blocked-drain tests; no physical file inventory, printer test or Windows UAC execution. UI/browser evidence reused unchanged from4.1; all UI bytes identical.')
 result['supersededTests']['reception_recovery_47.HelperRestart']='Explicit retry only, authorized by repeated UAC report; acquisition cases retained as411successor.'
 result['limitations'].append('420: local original-JPEG recording and MP4/timelapse share existing hub. Original Worker storage unchanged; cached file data keyed by actual SHA/profile, no live clocks. Cold processing of8.9million moves is not instantaneous. Unknown physical head is a position marker, not an invented fifth nozzle. Original IA/camera/controls/clocks intact. No coding repair agent. Windows and physical printers unverified.')
 result['limitations'].append('421: native target sequence phase recovery is an estimate, not exactXYZ. Three corroborated changes and a unique bounded file match required; ambiguous/missing/stale observations retain explicit pending status. Physical printers and Windows installer not executed. Parser/duration math/AI/camera/recording/control unchanged. Unknown heads stay visible as neutral unassigned inventory, not guessed dock occupants.')
 result['limitations'].append('422: only fixed right-hand head rendering and explicit per-print video destinations. Clock/parser/geometry/AI/camera acquisition/control unchanged421. New20case recording suite includes9original JPEG/MP4/limit/shutdown tests. Native picker uses includedpywebview API verified from wheel and mocked; Windows dialog physical test pending. Host browser directory chooser verified in Chrome. Raw counter fluctuations stay visible; isolated video63-65-63 never become validated anchors. External recordings indexed centrally; no silent fallback on path failure.')
 result['runtimeHashes']={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*') if p.is_file() and not any(v=='__pycache__' or v.startswith('.') for v in p.relative_to(ROOT).parts) and p.name!='VALIDACION_4_2_2_TEST.json'}
 (ROOT/'VALIDACION_4_2_2_TEST.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Installer blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
