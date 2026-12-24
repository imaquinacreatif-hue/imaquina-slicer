"""Release blocker: run behavioral regressions before constructing any installer.
Not an end-user prerequisite; all tooling is build-time only.
"""
from pathlib import Path
import hashlib,json,subprocess,sys,time
ROOT=Path(__file__).resolve().parent
NODE_TESTS='background_lead_57 first_boundary_56 file_origin_55 native_counter_validation_54 preparation_start_53 short_layer_continuity_52 single_tool_assignment_51 monotonic_start_50 tool_pattern_pacing_49 join_running_46 active_head_45 pickup_pause_44 layer_playback_40 command_timing_67 fleet_61 shared_start_66 ad5x_native_62 creator_preserved_v3 ad5x_continuous_69 solid_view_69 camera_worker_18 camera_surface_18 iphone_camera_28 camera_diagnostic_21 fleet_view_66 sync_recovery_67 sync_history_67 material_change_68 startup_phases_69 phase_preservation_69 creator_prefix_70 thermal_operations_72 false_thermal_hold_72 temperature_ui_73 temperature_affordance_74 thermal_transition_75 fan_ui_75 counter_conflict_75 supervised_motion_v3 pipeline_v3 large_file_v3 packed_model_v3 visual_motion_v3 i18n_v3 onboarding_301'.split()
PY_TESTS='fleet_protocol_66 fleet_backend_66 reception_recovery_47 relay_regression_66 source_rate_21 detached_support_74 creator_geometry layer_appearance_74 temperature_control_73 layer_consensus_74 creator_layer_pipeline_76 fan_control_75 nozzle_attachment_76 context_gate_31 network_recovery_77 supervisor_v3 visual_evidence_v3 bed_context_v3 geometry_cache_v3 technical_specs_v3 nozzle_blob_v3 http_311 installer_v3 installation_data_301 coexistence_31 current_file_31 fault_context_31 retained_recovery_311 previous_release_311'.split()
def sha(path):
 with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run():
 import compare_previous
 previous=compare_previous.compare(ROOT)
 result={'version':'3.1.1','base':'3.1.0','passed':False,'physicalPrinterVerified':False,'browserVisualVerified':False,'windowsInstallationVerified':False,'actualCurrentC5PGcodeAvailable':False,'actualFaultVideoAvailable':False,'currentAD5X47933417ByteFileAvailable':False,'cameraSourceLatencyVerified':False,'localesBundled':['es','en','fr'],'nativeModelChanged':False,'tests':[],'limitations':['Current AD5X/C5P G-code files were not supplied; the large-file case is controlled input of the same byte size, not a replay of those jobs.','Camera/body relative-motion correction is an estimate and requires verified source latency; unknown printer-side camera delay never proves exact physical synchronization.','Language catalogs cover the application workflows and installer; raw firmware and original technical diagnostic details remain original text.','Optical calibration cannot be copied across cameras; first-install cleanup requires fresh calibration for each camera.','No physical recording of the attached-first-layer fault exists; detection sequences are controlled/synthetic and require visible tracking, previously observed deposit and valid projection.','Current AD5X pre-start telemetry was not supplied; tests verify shared phase gating, not replay of that specific alert.','One historical relay test skips an unavailable external fixture; the skip is reported, not a pass of that case.','Chromium visual test was not executed because the browser binary is not installed; no browser-download prerequisite is added to the product.','Exact C5P72-layer1,833,110-byte G-code and actual counter fluctuations are replayed. Thermal histories/XYZ are absent: wait tests use controlled sensor states and are not physical execution verification. Prior support tests remain controlled.']}
 failures=[]
 def check(label,command):
  started=time.monotonic()
  try:
   p=subprocess.run(command,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
   row={'test':label,'passed':p.returncode==0,'seconds':round(time.monotonic()-started,3),'output':p.stdout}
  except (OSError,subprocess.TimeoutExpired) as e:row={'test':label,'passed':False,'output':str(e)}
  result['tests'].append(row);print(('PASS ' if row['passed'] else 'FAIL ')+label,flush=True)
  if not row['passed']:failures.append(label)
 check('approved_baseline',[sys.executable,'verify_baseline.py'])
 base=json.loads((ROOT/'REGRESION_BASE_77.json').read_text())['preservedFiles']
 historical_differences=[name for name,digest in base.items() if not (ROOT/name).is_file() or sha(ROOT/name)!=digest]
 # The new immutable previous-release comparison verifies this specifically
 # authorized recovery change; all other historical protections still apply.
 different=[name for name in historical_differences if name!='creator_gcode.py']
 result['authorizedHistoricalDifferences']=[name for name in historical_differences if name=='creator_gcode.py']
 if different:failures+=different
 result['preservedBaseFiles']=len(base);result['unexpectedChanges']=different
 manifest=json.loads((ROOT/'fleet_protocol_manifest.json').read_text());assets=manifest['assets']
 invalid=[name for name,h in assets.items() if sha(ROOT/name)!=h or sha(ROOT/'protocol_reference'/name)!=h]
 if invalid:failures+=invalid
 result['referenceMismatch']=invalid
 for name in NODE_TESTS:check(name,['node','tests/test_'+name+'.cjs'])
 for name in PY_TESTS:check(name,[sys.executable,'tests/test_'+name+'.py'])
 offline=json.loads((ROOT/'offline_manifest.json').read_text());bad=[r['path'] for r in offline['files'] if not (ROOT/r['path']).is_file() or sha(ROOT/r['path'])!=r['sha256']]
 if bad:failures+=bad
 result['offlineFilesVerified']=len(offline['files']);result['offlineMismatch']=bad
 result['previousReleaseComparison']=previous
 result['failures']=failures;result['passed']=not failures
 # Attest exact runtime inputs; packaging checks for edits after this gate.
 result['testInputHashes']={str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'tests').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 result['runtimeHashes']={p.name:sha(p) for p in ROOT.iterdir() if p.is_file() and p.suffix in {'.js','.py','.html','.css','.ps1','.spec'}}
 (ROOT/'VALIDACION_3_1_1.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 if failures:raise SystemExit('Packaging blocked: '+', '.join(failures))
 return result
if __name__=='__main__':run()
