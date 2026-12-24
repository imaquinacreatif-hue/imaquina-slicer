"""Exact published-alpha16 gate; only UI work reduction and build identity may differ."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ALLOWED={'release_info.py', 'panel.js', 'FUNCIONES_APROBADAS_BASE_28.json', 'protocol_reference/panel.js', 'fleet_protocol_manifest.json', 'protocol_reference/panel.html', 'protocol_reference/i18n.js', 'panel.html', 'i18n.js'}
def preserve():
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 base=json.loads((ROOT/'REGRESION_BASE_V_ALFA_16.json').read_text());auth=json.loads((ROOT/'AUTORIZACION_V_ALFA_17.json').read_text())
 changed={n for n,h in base.items() if not (ROOT/n).is_file() or sha(ROOT/n)!=h}
 assert changed==ALLOWED=={v['path'] for v in auth['changes']},(changed-ALLOWED,ALLOWED-changed)
 for v in auth['changes']:assert v['before']==base[v['path']] and v['after']==sha(ROOT/v['path']),v['path']
 for p in (ROOT/'historical_alfa16').iterdir():assert sha(p)==base[p.name],p.name
 old=json.loads((ROOT/'historical_alfa16/FUNCIONES_APROBADAS_BASE_28.json').read_text());current=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text())
 for section in ['protectedFiles','bridgeFunctions','detectorProtectedMethods','functionFingerprintAlgorithm']:assert old[section]==current[section],section
 for n,h in old['historicalManifestHashes'].items():assert current['historicalManifestHashes'][n]==h and sha(ROOT/n)==h,n
 for name in ['snapmaker_u1_live.js','u1_motion_smoothing.js','models.js','gcode_timing.js','parse_worker.js','surface_path_cache.js','machine_scenes.js','motion_live.js','moonraker_motion.py','camera.py','vision.py','native_detector.py','alerts.py','bridge.py']:assert sha(ROOT/name)==base[name],name
 oldPanel=(ROOT/'historical_alfa16/panel.js').read_text();newPanel=(ROOT/'panel.js').read_text()
 a=oldPanel.index("status.textContent=(task.model.toolChanges?");b=oldPanel.index("}else status.textContent=task.loading?",a)
 x=newPanel.index("const diagnosticText=(task.model.toolChanges?");y=newPanel.index("}else status.textContent=task.loading?",x)
 normalized=newPanel[:x]+oldPanel[a:b]+newPanel[y:]
 normalized=normalized.replace("uiApplicationVersion:document.documentElement?.getAttribute?.('data-ui-version')||null,",'')
 assert normalized==oldPanel,'panel changes limited to status DOM writes and diagnostic UI identity'

 import verify_baseline,fleet_protocol
 assert verify_baseline.verify() and fleet_protocol.integrity(ROOT)['ok']
 assets=json.loads((ROOT/'fleet_protocol_manifest.json').read_text())['assets']
 for n,h in assets.items():assert sha(ROOT/n)==h==sha(ROOT/'protocol_reference'/n),n
 deps=json.loads((ROOT/'offline_manifest.json').read_text())['files'];assert len(deps)==67
 for d in deps:assert sha(ROOT/d['path'])==d['sha256'],d['path']
 return dict(passed=True,base='0.1.0-alpha.16',changed=sorted(changed),originalOfflineComponentsVerified=67,approvedCoreParserGeometryClocksControlsAICameraImagesExact=True,historicalFilesTestsExact=True,nativeSubscribeObjectsExact=True,approvedU1MotionAndClockAdapterExact=True,windowsFreezeRootCauseVerified=False,physicalVerified=False,windowsVerified=False)
if __name__=='__main__':print(json.dumps(preserve(),indent=2))
