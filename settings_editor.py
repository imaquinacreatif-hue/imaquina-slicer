"""Typed, bounded print/material controls. No machine G-code or executable fields."""
import math

# Orca plate names and the filament keys that hold each plate's bed temperature.
PLATE_TEMPS={'Cool Plate':'cool_plate_temp','Engineering Plate':'eng_plate_temp','High Temp Plate':'hot_plate_temp','Textured PEI Plate':'textured_plate_temp','Textured Cool Plate':'textured_cool_plate_temp','Supertack Plate':'supertack_plate_temp'}
PLATES=list(PLATE_TEMPS)
def field(key,label,group,kind='number',lo=0,hi=1000,step=.01,choices=None,unit='',official=None,section=''):
 """choices: lista de valores, o {valor: nombre en el laminador oficial}. official/section: nombre oficial (en inglés)."""
 names=choices if isinstance(choices,dict) else {}
 return dict(key=key,label=label,group=group,kind=kind,min=lo,max=hi,step=step,choices=list(choices) if choices else None,unit=unit,official=official or '',section=section,names=names)
PLATE_NAMES={'Cool Plate':'Smooth Cool Plate|Cool Plate','Engineering Plate':'Engineering Plate','High Temp Plate':'Smooth High Temp Plate|High Temp Plate','Textured PEI Plate':'Textured PEI Plate','Textured Cool Plate':'Textured Cool Plate','Supertack Plate':'Cool Plate (SuperTack)|Supertack Plate'}
_LW='Line width';_SP1='Initial layer speed|First layer speed';_SP2='Other layers speed'
# 035: mismos nombres y opciones que el laminador oficial de cada marca (official_names.py).
PROCESS=[
 field('layer_height','Altura de capa','Calidad',lo=.04,hi=1,unit='mm',official='Layer height',section='Layer height'),field('initial_layer_print_height','Altura de primera capa','Calidad',lo=.04,hi=1,unit='mm',official='First layer height|Initial layer height',section='Layer height'),
 *[field(k,l,'Calidad',lo=.1,hi=2,unit='mm',official=o,section=_LW) for k,l,o in [('line_width','Ancho de línea','Default'),('initial_layer_line_width','Ancho de primera capa','First layer|Initial layer'),('outer_wall_line_width','Perímetro externo','Outer wall'),('inner_wall_line_width','Perímetro interno','Inner wall'),('top_surface_line_width','Relleno sólido superior','Top surface'),('sparse_infill_line_width','Relleno no denso','Sparse infill'),('internal_solid_infill_line_width','Relleno sólido interno','Internal solid infill'),('support_line_width','Línea de soportes','Support')]],
 field('seam_position','Costura','Calidad','select',choices={'aligned':'Aligned','nearest':'Nearest','random':'Random','back':'Back'},official='Seam position',section='Seam'),
 field('ironing_type','Alisado','Calidad','select',choices={'no ironing':'No ironing','top':'Top surfaces|All top surfaces','topmost':'Topmost surface|Topmost surface only','solid':'All solid layer|All solid layers'},official='Ironing Type|Ironing type',section='Ironing'),
 field('ironing_pattern','Patrón de alisado','Calidad','select',choices={'rectilinear':'Rectilinear','concentric':'Concentric'},official='Ironing Pattern|Ironing pattern',section='Ironing'),
 field('ironing_flow','Flujo de alisado','Calidad','percent',0,100,.1,unit='%',official='Ironing flow',section='Ironing'),field('ironing_spacing','Separación de líneas de alisado','Calidad',lo=0,hi=1,unit='mm',official='Ironing line spacing',section='Ironing'),field('ironing_speed','Velocidad de alisado','Calidad',lo=1,hi=1000,step=1,unit='mm/s',official='Ironing speed',section='Ironing'),
 field('wall_generator','Generador de perímetros','Calidad','select',choices={'classic':'Classic','arachne':'Arachne'},official='Wall generator',section='Wall generator'),
 *[field(k,l,'Calidad',kind,lo,hi,step,unit=u,official=o,section='Wall generator') for k,l,kind,lo,hi,step,u,o in [('wall_transition_angle','Ángulo de transición','number',1,59,1,'°','Wall transitioning threshold angle'),('wall_transition_filter_deviation','Margen de transición','percent',0,100,1,'%','Wall transitioning filter margin'),('wall_transition_length','Longitud de transición','percent',0,500,1,'%','Wall transition length'),('wall_distribution_count','Perímetros que se reparten','integer',1,100,1,'','Wall distribution count'),('min_bead_width','Ancho mínimo de perímetro','percent',0,100,1,'%','Minimum wall width'),('min_feature_size','Tamaño mínimo','percent',0,100,1,'%','Minimum feature size')]],
 field('wall_loops','Número de paredes','Fuerza','integer',0,30,1,official='Wall loops'),field('top_shell_layers','Capas superiores','Fuerza','integer',0,100,1,official='Top shell layers'),field('bottom_shell_layers','Capas inferiores','Fuerza','integer',0,100,1,official='Bottom shell layers'),field('sparse_infill_density','Densidad de relleno','Fuerza','percent',0,100,1,unit='%',official='Sparse infill density'),field('sparse_infill_pattern','Patrón de relleno','Fuerza','select',choices={'grid':'Grid','gyroid':'Gyroid','rectilinear':'Rectilinear','honeycomb':'Honeycomb','cubic':'Cubic','adaptivecubic':'Adaptive Cubic','alignedrectilinear':'Aligned Rectilinear','concentric':'Concentric','zig-zag':'Zig Zag'},official='Sparse infill pattern'),
 *[field(k,l,'Velocidad',lo=1,hi=1000,step=1,unit='mm/s',official=o,section=s) for k,l,o,s in [('initial_layer_speed','Primera capa','First layer|Initial layer',_SP1),('initial_layer_infill_speed','Relleno de primera capa','First layer infill|Initial layer infill',_SP1),('outer_wall_speed','Pared externa','Outer wall',_SP2),('inner_wall_speed','Pared interna','Inner wall',_SP2),('sparse_infill_speed','Relleno','Sparse infill',_SP2),('internal_solid_infill_speed','Relleno sólido','Internal solid infill',_SP2),('top_surface_speed','Superficie superior','Top surface',_SP2),('support_speed','Soportes','Support',_SP2),('travel_speed','Desplazamientos','Travel','Travel speed')]],
 field('default_acceleration','Aceleración','Velocidad',lo=100,hi=50000,step=100,unit='mm/s²',official='Normal printing',section='Acceleration'),
 field('enable_support','Activar soportes','Soportes','bool',official='Enable support',section='Support'),field('support_type','Tipo de soporte','Soportes','select',choices={'normal(auto)':'Normal (auto)|normal(auto)','normal(manual)':'Normal (manual)|normal(manual)','tree(auto)':'Tree (auto)|tree(auto)','tree(manual)':'Tree (manual)|tree(manual)'},official='Type',section='Support'),field('support_threshold_angle','Ángulo de soporte','Soportes','number',0,90,1,unit='°',official='Threshold angle',section='Support'),field('support_top_z_distance','Distancia Z superior','Soportes',lo=0,hi=2,unit='mm',official='Top Z distance',section='Advanced'),field('support_bottom_z_distance','Distancia Z inferior','Soportes',lo=0,hi=2,unit='mm',official='Bottom Z distance',section='Advanced'),
 field('support_base_pattern','Patrón de base','Soportes','select',choices={'default':'Default','rectilinear':'Rectilinear','rectilinear-grid':'Rectilinear grid','honeycomb':'Honeycomb','lightning':'Lightning','hollow':'Hollow'},official='Base pattern',section='Advanced'),
 field('support_interface_top_layers','Capas de interfaz','Soportes','integer',0,20,1,official='Top interface layers',section='Advanced'),
 field('support_interface_pattern','Patrón de interfaz','Soportes','select',choices={'auto':'Default','rectilinear':'Rectilinear','concentric':'Concentric','rectilinear_interlaced':'Rectilinear Interlaced','grid':'Grid'},official='Interface pattern',section='Advanced'),
 field('curr_bed_type','Placa de impresión','Otros','select',choices=PLATE_NAMES,official='Bed type',section='Bed type'),
 field('brim_type','Borde de adhesión','Otros','select',choices={'auto_brim':'Auto','brim_ears':'Mouse ear','outer_only':'Outer brim only','inner_only':'Inner brim only','outer_and_inner':'Outer and inner brim','no_brim':'No-brim'},official='Brim type',section='Brim'),field('brim_width','Ancho del borde','Otros',lo=0,hi=50,unit='mm',official='Brim width',section='Brim')]
# Lo que usa el motor cuando el perfil oficial no trae el ajuste (se muestra, no se escribe).
PROCESS_DEFAULTS={'brim_type':'auto_brim','ironing_type':'no ironing','ironing_pattern':'rectilinear','ironing_flow':'10%','ironing_spacing':'0.1','ironing_speed':'20','wall_generator':'arachne','support_base_pattern':'default','support_interface_pattern':'auto','wall_transition_angle':'10','wall_transition_filter_deviation':'25%','wall_transition_length':'100%','wall_distribution_count':'1','min_bead_width':'85%','min_feature_size':'25%'}
next(f for f in PROCESS if f['key']=='ironing_pattern')['names']['zig-zag']='Rectilinear'
# 044: pestaña «Multimaterial» como la del laminador oficial de cada marca (mismos nombres y secciones). `missing`: marcas
# cuyo programa oficial no tiene ese ajuste (comprobado en el programa instalado); a esas no se les enseña.
# Sin «Ángulo de rotación de la torre»: la torre la coloca el editor sin girar (tower_layout) y el giro la sacaría de su sitio.
def mm(key,label,kind='number',lo=0,hi=1000,step=.01,choices=None,unit='',official='',section='',missing=(),note=''):
 f=field(key,label,'Multimaterial',kind,lo,hi,step,choices,unit,official,section);f['missing']=frozenset(missing)
 if note:f['note']=note
 return f
_PT='Prime tower';_FF='Filament for Features';_OP='Ooze prevention';_FO='Flush options';_AD='Advanced'
_SLOTS={'0':'Default',**{str(i):str(i) for i in range(1,17)}}
MULTIMATERIAL=[
 mm('enable_prime_tower','Activar torre de purga','bool',official='Enable',section=_PT),
 mm('prime_tower_skip_points','Omitir puntos','bool',official='Skip points',section=_PT,missing={'Snapmaker'}),
 mm('prime_tower_enable_framework','Refuerzos internos','bool',official='Internal ribs',section=_PT),
 mm('prime_tower_width','Ancho de la torre',lo=2,hi=300,unit='mm',official='Width',section=_PT),
 mm('prime_volume','Volumen de purga',lo=0,hi=1000,unit='mm³',official='Prime volume',section=_PT),
 mm('prime_tower_brim_width','Ancho del borde de la torre',lo=-1,hi=100,unit='mm',official='Brim width',section=_PT),
 mm('prime_tower_infill_gap','Hueco del relleno','percent',100,300,1,unit='%',official='Infill gap',section=_PT,missing={'Snapmaker','Creality'}),
 mm('wipe_tower_bridging','Distancia máxima de puente',lo=0,hi=100,unit='mm',official='Maximal bridging distance',section=_PT,missing={'BBL'}),
 mm('wipe_tower_extra_spacing','Separación de las líneas de purga','percent',100,300,1,unit='%',official='Wipe tower purge lines spacing',section=_PT,missing={'BBL'}),
 mm('wipe_tower_extra_flow','Flujo extra al purgar','percent',100,300,1,unit='%',official='Extra flow for purging',section=_PT,missing={'BBL'}),
 mm('wipe_tower_max_purge_speed','Velocidad máxima de la torre',lo=10,hi=1000,step=1,unit='mm/s',official='Maximum wipe tower print speed',section=_PT,missing={'BBL'}),
 mm('wipe_tower_wall_type','Tipo de pared','select',choices={'rectangle':'Rectangle','cone':'Cone','rib':'Rib'},official='Wall type',section=_PT,missing={'BBL','Creality'}),
 mm('wipe_tower_cone_angle','Ángulo del cono de estabilización',lo=0,hi=90,step=1,unit='°',official='Stabilization cone apex angle',section=_PT,missing={'BBL'}),
 mm('wipe_tower_extra_rib_length','Longitud extra del refuerzo',lo=0,hi=300,unit='mm',official='Extra rib length',section=_PT,missing={'BBL','Creality'}),
 mm('wipe_tower_rib_width','Ancho del refuerzo',lo=0,hi=300,unit='mm',official='Rib width',section=_PT,missing={'BBL','Creality'}),
 mm('wipe_tower_fillet_wall','Pared redondeada','bool',official='Fillet wall',section=_PT,missing={'BBL','Creality'}),
 mm('wipe_tower_no_sparse_layers','Sin capas de baja densidad','bool',official='No sparse layers (beta)',section=_PT),
 mm('single_extruder_multi_material_priming','Purgar todos los extrusores','bool',official='Prime all printing extruders',section=_PT,missing={'BBL'}),
 mm('purge_in_prime_tower','Purgar en la torre','bool',official='Purge in prime tower',section=_PT,missing={'BBL'}),
 mm('enable_tower_interface_features','Funciones de interfaz de la torre','bool',official='Enable tower interface features',section=_PT,missing={'Snapmaker','Creality'}),
 mm('support_filament','Filamento de base de soporte','select',choices=_SLOTS,official='Support/raft base',section=_FF),
 mm('support_interface_filament','Filamento de interfaz de soporte','select',choices=_SLOTS,official='Support/raft interface',section=_FF),
 mm('wipe_tower_filament','Filamento de la torre','select',choices=_SLOTS,official='Wipe tower',section=_FF,missing={'BBL'}),
 mm('ooze_prevention','Activar prevención de rezumado','bool',official='Enable',section=_OP),
 mm('standby_temperature_delta','Variación de temperatura','integer',-400,400,1,unit='°C',official='Temperature variation',section=_OP),
 mm('preheat_time','Tiempo de precalentamiento',lo=0,hi=1000,unit='s',official='Preheat time',section=_OP,missing={'BBL'}),
 mm('preheat_steps','Pasos de precalentamiento','integer',1,100,1,official='Preheat steps',section=_OP,missing={'BBL'}),
 mm('flush_into_infill','Purgar en el relleno','bool',official="Flush into objects' infill",section=_FO),
 mm('flush_into_objects','Purgar en el objeto','bool',official='Flush into this object',section=_FO,note='Ojo: la pieza entera se usa para purgar y Orca deja de imprimir sus otros colores (zonas pintadas). Úsalo solo con piezas de un color.'),
 mm('flush_into_support','Purgar en los soportes','bool',official="Flush into objects' support",section=_FO),
 mm('interlocking_beam','Entrelazado de vigas','bool',official='Use beam interlocking',section=_AD),
 mm('interface_shells','Perímetros de interfaz','bool',official='Interface shells',section=_AD),
 mm('mmu_segmented_region_max_width','Ancho máximo de una región segmentada',lo=0,hi=100,unit='mm',official='Maximum width of a segmented region',section=_AD),
 mm('mmu_segmented_region_interlocking_depth','Profundidad de entrelazado de una región',lo=0,hi=100,unit='mm',official='Interlocking depth of a segmented region',section=_AD),
 mm('interlocking_beam_width','Ancho de viga de entrelazado',lo=.01,hi=10,unit='mm',official='Interlocking beam width',section=_AD),
 mm('interlocking_orientation','Dirección de entrelazado',lo=0,hi=360,step=.5,unit='°',official='Interlocking direction',section=_AD),
 mm('interlocking_beam_layer_count','Capas de vigas de entrelazado','integer',1,100,1,official='Interlocking beam layers',section=_AD),
 mm('interlocking_depth','Profundidad de entrelazado','integer',1,100,1,official='Interlocking depth',section=_AD),
 mm('interlocking_boundary_avoidance','Evitar los límites del entrelazado','integer',0,100,1,official='Interlocking boundary avoidance',section=_AD)]
PROCESS+=MULTIMATERIAL
# Lo que usa el motor si el perfil no lo trae (leído de los proyectos que devuelve el propio motor).
PROCESS_DEFAULTS.update({'enable_prime_tower':'0','prime_tower_skip_points':'1','prime_tower_enable_framework':'0','prime_tower_width':'35','prime_volume':'45','prime_tower_brim_width':'3','prime_tower_infill_gap':'150%','wipe_tower_bridging':'10','wipe_tower_extra_spacing':'100%','wipe_tower_extra_flow':'100%','wipe_tower_max_purge_speed':'90','wipe_tower_wall_type':'rib','wipe_tower_cone_angle':'0','wipe_tower_extra_rib_length':'0','wipe_tower_rib_width':'8','wipe_tower_fillet_wall':'1','wipe_tower_no_sparse_layers':'0','single_extruder_multi_material_priming':'0','purge_in_prime_tower':'0','enable_tower_interface_features':'0','support_filament':'0','support_interface_filament':'0','wipe_tower_filament':'0','ooze_prevention':'0','standby_temperature_delta':'-5','preheat_time':'30','preheat_steps':'1','flush_into_infill':'0','flush_into_objects':'0','flush_into_support':'1','interlocking_beam':'0','interface_shells':'0','mmu_segmented_region_max_width':'0','mmu_segmented_region_interlocking_depth':'0','interlocking_beam_width':'0.8','interlocking_orientation':'22.5','interlocking_beam_layer_count':'2','interlocking_depth':'2','interlocking_boundary_avoidance':'2'})
OFFICIAL_TEXTS=sorted({t for f in PROCESS for t in (f['official'],f['section'],*f['names'].values()) if t})
FILAMENT=[
 field('filament_type','Material','Filamento','select',choices=['PLA','PETG','TPU','ABS','ASA','PA','PC','PVA','HIPS','PLA-CF','PETG-CF','PA-CF']),
 field('nozzle_temperature','Temperatura de boquilla','Filamento','integer',150,350,1,unit='°C'),field('nozzle_temperature_initial_layer','Boquilla primera capa','Filamento','integer',150,350,1,unit='°C'),
 field('hot_plate_temp','Temperatura de cama lisa (High Temp / PEI lisa)','Filamento','integer',0,130,1,unit='°C'),field('hot_plate_temp_initial_layer','Cama lisa primera capa','Filamento','integer',0,130,1,unit='°C'),field('textured_plate_temp','Temperatura de cama texturizada','Filamento','integer',0,130,1,unit='°C'),field('textured_plate_temp_initial_layer','Cama texturizada primera capa','Filamento','integer',0,130,1,unit='°C'),field('cool_plate_temp','Temperatura de cama fría (Cool Plate)','Filamento','integer',0,130,1,unit='°C'),field('cool_plate_temp_initial_layer','Cama fría primera capa','Filamento','integer',0,130,1,unit='°C'),field('eng_plate_temp','Temperatura de placa de ingeniería','Filamento','integer',0,130,1,unit='°C'),field('eng_plate_temp_initial_layer','Placa de ingeniería primera capa','Filamento','integer',0,130,1,unit='°C'),field('textured_cool_plate_temp','Temperatura de placa fría texturizada','Filamento','integer',0,130,1,unit='°C'),field('textured_cool_plate_temp_initial_layer','Placa fría texturizada primera capa','Filamento','integer',0,130,1,unit='°C'),field('supertack_plate_temp','Temperatura de placa Supertack','Filamento','integer',0,130,1,unit='°C'),field('supertack_plate_temp_initial_layer','Placa Supertack primera capa','Filamento','integer',0,130,1,unit='°C'),
 field('filament_flow_ratio','Factor de flujo','Filamento',lo=.5,hi=1.5,step=.005),field('filament_max_volumetric_speed','Flujo volumétrico máximo','Filamento',lo=.5,hi=100,unit='mm³/s'),field('filament_density','Densidad del filamento','Filamento',lo=.5,hi=5,unit='g/cm³'),field('filament_cost','Costo por kg','Filamento',lo=0,hi=1000,step=.1),
 field('fan_min_speed','Ventilador mínimo','Filamento','integer',0,100,1,unit='%'),field('fan_max_speed','Ventilador máximo','Filamento','integer',0,100,1,unit='%'),field('close_fan_the_first_x_layers','Capas iniciales sin ventilador','Filamento','integer',0,100,1),field('full_fan_speed_layer','Capa en la que el ventilador llega al máximo','Filamento','integer',0,1000,1),field('additional_cooling_fan_speed','Ventilador auxiliar','Filamento','integer',0,100,1,unit='%'),field('overhang_fan_speed','Ventilador en voladizos','Filamento','integer',0,100,1,unit='%'),field('filament_retraction_length','Retracción del material','Filamento',lo=0,hi=20,unit='mm'),field('filament_retraction_speed','Velocidad de retracción','Filamento',lo=0,hi=150,step=1,unit='mm/s'),field('enable_pressure_advance','Activar pressure advance','Filamento','bool'),field('pressure_advance','Pressure advance','Filamento',lo=0,hi=2,step=.001)]

def schema(kind):
 if kind not in ('process','filament'):raise ValueError('Tipo de perfil no editable')
 return PROCESS if kind=='process' else FILAMENT

def validate(kind,values,base):
 if not isinstance(values,dict):raise ValueError('Los ajustes deben ser un objeto')
 allowed={f['key']:f for f in schema(kind)};result={}
 for key,value in values.items():
  if key not in allowed:raise ValueError('Ajuste no permitido: '+key)
  f=allowed[key]
  if f['kind']=='select':
   original=base.get(key);original=original[0] if isinstance(original,list) and original else original
   if value not in f['choices'] and (not value or value!=original):raise ValueError('Opción no válida para '+f['label'])
   text=value
  elif f['kind']=='bool':
   if type(value) is not bool:raise ValueError('Valor no válido para '+f['label'])
   text='1' if value else '0'
  else:
   if type(value) not in (int,float) or not math.isfinite(value) or not f['min']<=value<=f['max'] or (f['kind']=='integer' and int(value)!=value):raise ValueError('Revisa el rango de '+f['label'])
   text=format(value,'.9g')+('%' if f['kind']=='percent' else '')
  original=base.get(key)
  # Keep the engine's scalar/per-variant representation when editing.
  result[key]=[text]*max(1,len(original)) if isinstance(original,list) or (kind=='filament' and key not in ('name','type')) else text
 return result

def editor_values(kind,base,vendor='',lang='es'):
 from official_names import name
 fields=[]
 for f in schema(kind):
  if vendor in f.get('missing',()):continue
  value=base.get(f['key'])
  if isinstance(value,list):value=value[0] if value else ''
  default=PROCESS_DEFAULTS.get(f['key'],'') if kind=='process' else ''
  row={k:v for k,v in f.items() if k not in ('official','names','missing')}
  row.update(value=str(value) if value not in (None,'') else default,section=name(f['section'],vendor,lang) if f['section'] else '')
  if f['official']:row.update(label=name(f['official'],vendor,lang),named=True)
  if f['names']:row['labels']={v:name(t,vendor,lang) for v,t in f['names'].items()}
  fields.append(row)
 return fields
