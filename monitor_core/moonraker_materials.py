"""Normalize published AFC lanes and file metadata; cached colours are never live slots."""
import re,math,json

def colour(v):
 s=str(v or '').strip().lstrip('#')
 return '#'+s.upper() if re.fullmatch('[0-9a-fA-F]{6}',s) else None

def physical(name):
 return 0 if name=='extruder' else int(name[8:]) if re.fullmatch(r'extruder\d+',str(name)) else None

def mapped_tool(value):
 if isinstance(value,list):
  if len(value)!=1:return None
  value=value[0]
 match=re.fullmatch(r'T(\d+)',str(value),re.I)
 return int(match[1]) if match else None

def lane_extruder(v,settings):
 cfg=settings.get('afc_extruder '+str(v.get('extruder')),settings.get('AFC_extruder '+str(v.get('extruder')),{}))
 return cfg.get('extruder_name') or v.get('extruder')

def runtime_map(objs,settings,names):
 result={}
 for name,v in objs.items():
  if not name.startswith(('AFC_lane ','AFC_stepper ')) or not isinstance(v,dict):continue
  logical=mapped_tool(v.get('map'));ext=lane_extruder(v,settings)
  # Klipper calls its first heater extruder; AFC may name its lane extruder0.
  if ext=='extruder0' and ext not in names and 'extruder' in names:ext='extruder'
  tool=physical(ext)
  if logical is None or tool is None or ext not in names:continue
  key=str(logical)
  if key in result and result[key]!=tool:return {}
  if tool in result.values() and result.get(key)!=tool:return {}
  result[key]=tool
 return result

def filament_presence(v):
 # Not loaded into the tool does not mean an empty spool: use lane sensors.
 states=[v[k] for k in ('load','prep','tool_loaded') if type(v.get(k)) is bool]
 if any(states):return True
 if type(v.get('load')) is bool and type(v.get('prep')) is bool:return False
 return None

def configured_map(settings,names):
 result={}
 for name,cfg in settings.items():
  if not name.lower().startswith('afc_extruder ') or not isinstance(cfg,dict):continue
  logical=mapped_tool(cfg.get('map'))
  extruder=cfg.get('extruder_name') or name.split(' ',1)[1]
  tool=physical(extruder)
  if logical is not None and tool is not None and extruder in names:result[str(logical)]=tool
 return result if len(set(result.values()))==len(result) else {}

def normalize(objs,settings,active_tool):
 lanes=[];materials={};maps={};conflicts=set()
 for object_name,v in objs.items():
  if not object_name.startswith(('AFC_lane ','AFC_stepper ')) or not isinstance(v,dict):continue
  logical=mapped_tool(v.get('map'))
  if logical is None:continue
  name=v.get('name') or object_name.split(' ',1)[1]
  cfg=settings.get('afc_extruder '+str(v.get('extruder')),settings.get('AFC_extruder '+str(v.get('extruder')),{}))
  ext=cfg.get('extruder_name') or v.get('extruder');tool=physical(ext)
  material=str(v.get('material') or '')[:80];color=colour(v.get('color'))
  lane=dict(slot=logical+1,color=color,material=material,lane=name,source='moonraker-afc',present=filament_presence(v))
  if tool is not None:
   lane['physicalTool']=tool
   if tool in materials and (materials[tool]['color']!=color or materials[tool]['material']!=material):conflicts.add(tool)
   if lane['present'] is not False and (color or material):materials[tool]=dict(head=tool,color=color,material=material)
   maps[str(logical)]=tool
  lanes.append(lane)
 if len({v['slot'] for v in lanes})!=len(lanes):return dict(slots=[],materialStatus='ambiguous-afc-map')
 current=objs.get('AFC',{}).get('current_load');selected=next((v for v in lanes if v['lane']==current),None)
 stable=bool(selected and selected.get('physicalTool')==active_tool)
 result=dict(slots=lanes,materialStatus='live-afc' if lanes else 'not-reported',headMaterials=[v for k,v in materials.items() if k not in conflicts])
 if stable:
  result.update(reportedSlot=selected['slot'],displaySlot=selected['slot'],activeSlot=selected['slot'],activeSlotSource='moonraker-afc-current-load-and-toolhead')
  if selected['material']:result['consumptionEvidence']=dict(tool=active_tool,slot=selected['slot'],material=selected['material'],color=selected['color'],source='native-afc-lane-and-toolhead')
 return result

def metadata(meta):
 def values(v):
  # Moonraker slicer metadata may encode its arrays inside JSON strings.
  if isinstance(v,str):
   if len(v)>65536:return []
   if v.lstrip().startswith('['):
    try:v=json.loads(v)
    except (ValueError,TypeError):return []
   else:v=[s.strip() for s in v.split(';')]
  if not isinstance(v,list) or len(v)>256:return []
  return [x if type(x) in (str,int,float) else '' for x in v]
 materials=values(meta.get('filament_type'));colors=values(meta.get('filament_colors'));weights=values(meta.get('filament_weights'))
 planned=[]
 for i in range(max(len(materials),len(colors))):
  material=materials[i] if i<len(materials) else materials[0] if len(materials)==1 else ''
  row=dict(tool=i,material=str(material)[:80],color=colour(colors[i]) if i<len(colors) else None,source='gcode-metadata',grams=None)
  if i<len(weights):
   try:
    v=float(weights[i]);row['grams']=v if math.isfinite(v) and v>=0 else None
   except (ValueError,TypeError):pass
  planned.append(row)
 return dict(planned=planned,plannedToolCount=len(planned),plannedSource='moonraker-file-metadata')
