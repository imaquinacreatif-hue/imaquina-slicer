"""Build-time reference generation, only after approved baseline validation."""
import hashlib,json,shutil,subprocess,sys
from pathlib import Path
ASSETS=('onboarding.js','packed_model.js','visual_motion.js','translations.json','i18n.js','supervisor_ui.js','pipeline.js','motion_supervisor.js','creator_inspection.js','fan_controls.js','temperature_controls.js','models.js','gcode_timing.js','layer_playback_clock.js','parse_worker.js','panel.js','panel.html','panel.css','creator_live.js','camera_stream_worker.js','tool_changes.js')
def prepare(root):
 root=Path(root)
 subprocess.run([sys.executable,str(root/'verify_baseline.py')],check=True)
 namespace={};exec(compile((root/'release_info.py').read_text(),str(root/'release_info.py'),'exec'),namespace)
 reference=root/'protocol_reference';reference.mkdir(exist_ok=True)
 for name in ASSETS:shutil.copyfile(root/name,reference/name)
 manifest=dict(schema=1,engine='shared-c5p-gcode',version=namespace['VERSION'],assets={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ASSETS})
 (root/'fleet_protocol_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
 return manifest
if __name__=='__main__':prepare(Path(__file__).resolve().parent)
