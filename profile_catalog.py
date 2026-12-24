# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Perfiles del programa oficial de cada marca (tools/dev/perfiles_oficiales.py); la herencia se resuelve antes de usarlos."""
import hashlib,json,re,os,uuid,threading
import machine_settings,nozzle_variants
from functools import lru_cache,wraps
from settings_editor import validate,editor_values
from pathlib import Path
ROOT=Path(__file__).resolve().parent
# 030: modelos 3D de cama de los perfiles del motor incluido (motor/resources/profiles/<marca>/*.stl)
ENGINE_PROFILES=ROOT/'motor'/'resources'/'profiles';OFFICIAL_BEDS=ROOT/'bed_assets'/'modelos';BED_MODELS={}
def bed_model_token(vendor,name):return hashlib.sha256(f'{vendor}/{name}'.encode('utf8')).hexdigest()[:16]
def bed_model_file(token):
    if token not in BED_MODELS:
        for p in [*ENGINE_PROFILES.glob('*/*.stl'),*OFFICIAL_BEDS.glob('*/*.stl')]:BED_MODELS.setdefault(bed_model_token(p.parent.name,p.name),p)
    return BED_MODELS.get(token)
PORTABLE={'layer_height','initial_layer_print_height','wall_loops','top_shell_layers','bottom_shell_layers','sparse_infill_density','sparse_infill_pattern','enable_support','support_type','support_threshold_angle','brim_type','brim_width','seam_position','ironing_type'}

def canonical(model):
    s=re.sub('[^a-z0-9]','',str(model).lower())
    if s in ('c5p','creator5pro','flashforgecreator5pro'):return 'flashforgecreator5pro'
    if s in ('c5','creator5','flashforgecreator5'):return 'flashforgecreator5'
    if 'ad5x' in s:return 'flashforgead5x'
    if s in ('u1','snapmakeru1'):return 'snapmakeru1'
    if 'ender3v3ke' in s:return 'crealityender3v3ke'
    if s.startswith('bambulab'):return s
    if re.fullmatch('(a1mini|a1|a2l|h2d|h2dpro|h2s|h2c|p3c|h3c)',s):return 'bambulab'+s
    return s

# Creality Print escribe como texto suelto lo que los demás escriben como lista por material: sin esto se perdería.
TEXT_KEYS={'name','inherits','type','from','setting_id','filament_id','instantiation','compatible_printers','compatible_printers_condition','compatible_prints','compatible_prints_condition','include','description','version','is_custom_defined','renamed_from','url','filament_settings_id'}
AREA_KEYS=('printable_area','bed_exclude_area')
def normalized(kind,value):
    if kind=='filament':
        return {k:[v] if k not in TEXT_KEYS and isinstance(v,(str,int,float)) else v for k,v in value.items()}
    if kind=='machine':
        for key in AREA_KEYS:
            if isinstance(value.get(key),str):value[key]=[v for v in value[key].split(',') if v]
        if isinstance(value.get('nozzle_diameter'),str):value['nozzle_diameter']=value['nozzle_diameter'].replace(';',',').split(',')
    return value

# Valores que usa el programa oficial cuando un material no trae la clave (al combinar materiales distintos).
FILAMENT_DEFAULTS={'filament_flow_ratio':'1','filament_diameter':'1.75','filament_density':'0','filament_max_volumetric_speed':'2','enable_pressure_advance':'0','pressure_advance':'0.02','adaptive_pressure_advance':'0','fan_max_speed':'100','fan_min_speed':'20','close_fan_the_first_x_layers':'1','full_fan_speed_layer':'0','enable_overhang_bridge_fan':'1','overhang_fan_speed':'100','overhang_fan_threshold':'95%','fan_cooling_layer_time':'60','slow_down_for_layer_cooling':'1','slow_down_layer_time':'5','slow_down_min_speed':'10','dont_slow_down_outer_wall':'0','reduce_fan_stop_start_freq':'0','additional_cooling_fan_speed':'0','support_material_interface_fan_speed':'-1','ironing_fan_speed':'-1','internal_bridge_fan_speed':'-1','activate_air_filtration':'0','activate_chamber_temp_control':'0','chamber_temperature':'0','chamber_temperatures':'0','filament_soluble':'0','filament_is_support':'0','temperature_vitrification':'100','filament_minimal_purge_on_wipe_tower':'15','filament_shrink':'100%','filament_shrinkage_compensation_z':'100%','filament_start_gcode':'','filament_end_gcode':'','required_nozzle_HRC':'0','filament_cost':'0','filament_adhesiveness_category':'0','idle_temperature':'0','filament_multitool_ramming':'0','filament_loading_speed':'28','filament_loading_speed_start':'3','filament_unloading_speed':'90','filament_unloading_speed_start':'100','filament_cooling_moves':'4','filament_cooling_initial_speed':'2.2','filament_cooling_final_speed':'3.4','filament_toolchange_delay':'0','filament_load_time':'0','filament_unload_time':'0'}
FILAMENT_NULLABLE=re.compile('filament_(retract|deretraction|wipe|z_hop|long_retractions)')

@lru_cache(maxsize=1)
def official_sources():
    try:return json.loads((ROOT/'catalog'/'origen.json').read_text(encoding='utf8'))
    except (OSError,ValueError):return {}

@lru_cache(maxsize=1)
def migrated_ids():
    try:return json.loads((ROOT/'catalog'/'migracion.json').read_text(encoding='utf8'))
    except (OSError,ValueError):return {}

# Lo que el perfil no dice lo pone cada programa con su valor propio, y no siempre es el del motor incluido
# (medido comparando el G-code de los programas oficiales con el nuestro).
OFFICIAL_DEFAULTS=dict(
    Snapmaker=dict(resonance_avoidance='0',max_bridge_length='0',machine_max_junction_deviation=['0','0']),
    Flashforge=dict(wipe_tower_type='type1',filament_change_length=['0']),
    BBL=dict(accel_to_decel_enable='0',flush_multiplier='1',bed_temperature_formula='by_first_filament',exclude_object='1',precise_outer_wall='0',seam_gap='15%',seam_slope_conditional='1',seam_slope_inner_walls='1',travel_jerk='9'))

# Refrigeración de la cámara de la U1 según el material más blando, medida laminando sus 48 materiales con Snapmaker Orca:
# 2 (fuerte) PLA/TPU/PVA, 1 (suave) PETG y PLA resistentes al calor, 0 (conservar calor) ABS/ASA/PA/PC.
def chamber_cooling(materials):
    def soft(m):
        v=m.get('temperature_vitrification');v=v[0] if isinstance(v,list) and v else v
        try:return float(v)
        except (TypeError,ValueError):return 45.
    low=min([soft(m) for m in materials] or [45.]);return 2 if low<=50 else 1 if low<80 else 0

# Variables que el G-code oficial de cada marca usa y el motor incluido no conoce: se escriben ya resueltas.
def engine_placeholders(merged,materials,cover=None):
    truth=lambda key:'true' if str(merged.get(key,'0')).strip('[]\'"') in ('1','true') else 'false'
    values=dict(chamber_cooling_mode=str(chamber_cooling(materials) if cover is None else cover),multicolor_method=truth('multicolor_method'),flush_into_skeleton=truth('flush_into_skeleton'),time_flush_has_toolchange='false',initial_layer_height=str(merged.get('initial_layer_print_height','0.2')),flush_length_5='0')
    pattern=re.compile(r'\b('+'|'.join(values)+r')\b')
    def fix(text):return re.sub(r'\{[^{}]*\}|\[[a-z_0-9]+\]',lambda m:values[m[0][1:-1]] if m[0][1:-1] in values else pattern.sub(lambda v:values[v[1]],m[0]),text) if isinstance(text,str) else text
    # Valores que el motor no admite (los programas oficiales sí): el más cercano que acepta.
    if str(merged.get('raft_first_layer_expansion',''))=='-1':merged.pop('raft_first_layer_expansion')
    for key in ('retraction_distances_when_cut','filament_retraction_distances_when_cut'):
        if key in merged:
            clip=lambda v:v if not re.fullmatch(r'[\d.]+',str(v)) else '%g'%min(18.,max(10.,float(v)))
            merged[key]=[clip(v) for v in merged[key]] if isinstance(merged[key],list) else clip(merged[key])
    for key in list(merged):
        if key.endswith('gcode'):
            value=merged[key];merged[key]=[fix(v) for v in value] if isinstance(value,list) else fix(value)

# 043: biblioteca común de materiales genéricos que trae el MISMO programa oficial (Flash Studio y Snapmaker Orca la muestran
# para todas sus impresoras: «Generic PETG @System»…). Va en catalog/<marca>/OrcaFilamentLibrary/, aparte de los de la marca,
# porque sus bases (fdm_filament_pet…) tienen el mismo nombre y valores distintos.
LIBRARY='OrcaFilamentLibrary'
def profile_vendor(rel):
    parts=Path(rel).parts
    return (parts[-4],True) if len(parts)>=4 and parts[-3]==LIBRARY else (parts[-3] if len(parts)>=3 else '',False)

_TOKEN=re.compile(r'\s*(?:(?P<s>"(?:[^"\\]|\\.)*")|(?P<n>-?\d+(?:\.\d+)?)|(?P<o>==|!=|=~|!~|<=|>=|<|>|\(|\))|(?P<r>/(?:[^/\\]|\\.)*/)|(?P<i>[A-Za-z_][A-Za-z_0-9]*(?:\[\d+\])?))')
def condition_ok(text,machine):
    """Condición «compatible_printers_condition» del programa oficial (printer_model == "X" and not (...)). Si no se entiende: no."""
    text=str(text or '').strip()
    if not text:return True
    tokens=[];at=0
    while at<len(text):
        m=_TOKEN.match(text,at)
        if not m or m.end()==at:
            if text[at:].strip()=='':break
            return False
        at=m.end();kind=m.lastgroup;tokens.append((kind,m.group(kind)))
    def value(tok):
        kind,t=tok
        if kind=='s':return t[1:-1].replace('\\"','"')
        if kind=='n':return float(t)
        if kind=='i':
            name,_,idx=t.partition('[');v=machine.get(name,'')
            if isinstance(v,list):v=v[int(idx[:-1])] if idx and int(idx[:-1])<len(v) else (v[0] if v else '')
            try:return float(v)
            except (TypeError,ValueError):return str(v)
        raise ValueError(t)
    pos=[0]
    def peek():return tokens[pos[0]] if pos[0]<len(tokens) else (None,None)
    def take():t=peek();pos[0]+=1;return t
    def compare():
        if peek()==('o','('):
            take();r=either()
            if take()!=('o',')'):raise ValueError(')')
            return r
        if peek()==('i','not'):take();return not compare()
        a=value(take());op=peek()
        if op[0]!='o' or op[1] in ('(',')'):return bool(a)
        take();b=take()
        if op[1] in ('=~','!~'):
            hit=b[0]=='r' and re.search(b[1][1:-1],str(a)) is not None
            return hit if op[1]=='=~' else not hit
        b=value(b)
        if isinstance(a,float)!=isinstance(b,float):a,b=str(a),str(b)
        return {'==':a==b,'!=':a!=b,'<':a<b,'>':a>b,'<=':a<=b,'>=':a>=b}[op[1]]
    def both():
        r=compare()
        while peek()==('i','and'):take();r=compare() and r
        return r
    def either():
        r=both()
        while peek()==('i','or'):take();r=both() or r
        return r
    try:
        r=either();return bool(r) and pos[0]==len(tokens)
    except (ValueError,IndexError,TypeError,KeyError,re.error):return False

def official_source(vendor):
    data=official_sources().get(vendor)
    return 'Perfiles oficiales de '+data['programa']+' '+data['version'] if data else 'Perfiles oficiales incluidos'

def catalog_locked(fn):
    @wraps(fn)
    def wrapped(self,*args,**kwargs):
        with self.lock:return fn(self,*args,**kwargs)
    return wrapped

def profile_rows(root,use_index):
    index=ROOT/'profiles_index.json'
    if use_index and root==ROOT/'catalog' and index.is_file():
        try:
            data=json.loads(index.read_text(encoding='utf8'))
            if data.get('format')==33:
                for row in data['rows']:yield root/row['path'],row['value']
                return
        except (ValueError,OSError,KeyError):pass
    for path in sorted(root.rglob('*.json')):yield path,None

class Catalog:
    def __init__(self,roots=None,custom_directory=None):
        self.lock=threading.RLock();self.custom_path=Path(custom_directory)/"perfiles_personales.json" if custom_directory else None;self.personal={}
        self.items={};self.names={};self.cache={};self.options_cache={};self.errors=[]
        for root in roots or [ROOT/'catalog']:
            root=Path(root)
            if not root.is_dir():continue
            for path,cached_value in profile_rows(root,roots is None):
                if path.parent.name not in ('machine','process','filament'):continue
                try:
                    value=cached_value if cached_value is not None else json.loads(path.read_text(encoding='utf-8-sig'))
                    if not isinstance(value,dict):continue
                    name=value.get('name',path.stem);kind=value.get('type',path.parent.name)
                    if kind not in ('machine','process','filament'):continue
                    key=hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:20];vendor,library=profile_vendor(path.relative_to(root))
                    row=dict(id=key,name=name,kind=kind,vendor=vendor,path=path,value=value,library=library)
                    self.items[key]=row;self.names.setdefault((kind,name),[]).append(key)
                except (ValueError,OSError) as e:self.errors.append(str(path.name)+': '+str(e))
        if self.custom_path and self.custom_path.exists():
            try:
                saved=json.loads(self.custom_path.read_text(encoding='utf8'))
                if not isinstance(saved,dict):raise ValueError('Perfiles personales no válidos')
                for key,row in saved.items():
                    try:self._install_personal(key,row)
                    except (ValueError,KeyError,TypeError) as e:self.errors.append(str(e))
            except (OSError,ValueError) as e:self.errors.append(str(e))

    def current_id(self,key):
        """033: un perfil guardado con el catálogo anterior pasa al equivalente del programa oficial."""
        return key if not isinstance(key,str) or key in self.items else migrated_ids().get(key,key)

    def _install_personal(self,key,row):
        row=dict(row,base=self.current_id(row['base']),machine=self.current_id(row['machine']))
        if not re.fullmatch('personal-[a-f0-9]{32}',key):raise ValueError('Identificador de perfil personal no válido')
        base=self.item(row['base'],row['kind']);machine=self.item(row['machine'],'machine')
        updates=validate(row['kind'],row['values'],base);value=dict(base,**updates)
        value.update(name=row['name'],inherits='',instantiation='true',compatible_printers=[machine['name']],compatible_printers_condition='')
        self.items[key]=dict(id=key,name=row['name'],kind=row['kind'],vendor=self.items[row['machine']]['vendor'],path=self.custom_path,value=value,base_id=row['base'],user_values=row['values'])
        self.personal[key]=row;self.cache.pop(key,None);self.options_cache.clear()

    @catalog_locked
    def save_personal(self,model,machine,base,kind,name,values,replace_id=None):
        options=self.options(model,machine);allowed=options['processes' if kind=='process' else 'filaments']
        if kind not in ('process','filament') or base not in {p['id'] for p in allowed}:raise ValueError('El perfil base no corresponde al destino')
        if not isinstance(name,str) or not name.strip() or len(name)>120:raise ValueError('Escribe un nombre de perfil de 1 a 120 caracteres')
        parent=self.items[base];root_id=parent.get('base_id',base);merged=dict(parent.get('user_values',{}));merged.update(values)
        validate(kind,merged,self.item(root_id,kind))
        key=replace_id if replace_id in self.personal and replace_id==base else 'personal-'+uuid.uuid4().hex
        row=dict(base=root_id,machine=machine,kind=kind,name=name.strip(),values=merged)
        old_items=dict(self.items);old_personal=dict(self.personal);old_cache=dict(self.cache)
        try:
            self._install_personal(key,row)
            if not self.custom_path:raise ValueError('No hay destino para guardar perfiles personales')
            self.custom_path.parent.mkdir(parents=True,exist_ok=True)
            temp=self.custom_path.with_suffix('.pending');temp.write_text(json.dumps(self.personal,ensure_ascii=False,indent=2),encoding='utf8');os.replace(temp,self.custom_path)
        except Exception:
            self.items=old_items;self.personal=old_personal;self.cache=old_cache;raise
        return dict(ok=True,id=key,name=row['name'])

    @catalog_locked
    def editor(self,key,kind,lang='es'):
        key=self.current_id(key);value=self.item(key,kind)
        return dict(ok=True,id=key,kind=kind,name=value['name'],fields=editor_values(kind,value,self.items[key]['vendor'],lang),personal=key in self.personal)

    @catalog_locked
    def resolve(self,key,stack=()):
        if key in self.cache:return dict(self.cache[key])
        if key in stack or len(stack)>30:raise ValueError('Herencia de perfil circular')
        row=self.items[key];value=row['value'];base={}
        parent=value.get('inherits')
        if parent:
            candidates=self.names.get((row['kind'],parent),[])
            same=[k for k in candidates if self.items[k]['vendor']==row['vendor'] and self.items[k].get('library',False)==row.get('library',False)]
            ids=same or [k for k in candidates if self.items[k]['vendor']=='OrcaFilamentLibrary'] or ([k for k in candidates if self.items[k]['vendor']=='BBL'] if row['vendor']=='OrcaFilamentLibrary' else []) or candidates
            if not ids:raise ValueError('Falta perfil base: '+parent)
            if len(ids)>1:raise ValueError('Perfil base ambiguo: '+parent)
            base=self.resolve(ids[0],stack+(key,))
        # Bambu Studio: las plantillas de «include» van encima del padre y debajo de lo propio.
        for extra in value.get('include') or []:
            ids=[k for k in self.names.get((row['kind'],extra),[]) if self.items[k]['vendor']==row['vendor'] and self.items[k].get('library',False)==row.get('library',False)]
            if not ids:raise ValueError('Falta perfil base: '+extra)
            base.update({k:v for k,v in self.resolve(ids[0],stack+(key,)).items() if k not in ('name','inherits','instantiation','type','from','setting_id','filament_id','compatible_printers')})
        base.update(value);base['inherits']='';base=normalized(row['kind'],base);self.cache[key]=dict(base);return base
    @catalog_locked
    def item(self,key,kind):
        key=self.current_id(key)
        if key not in self.items or self.items[key]['kind']!=kind:raise ValueError('Selecciona un perfil de '+kind)
        return self.resolve(key)
    @catalog_locked
    def options(self,model,machine_id=None):
        machine_id=self.current_id(machine_id)
        cache_key=(canonical(model),machine_id)
        if cache_key in self.options_cache:return self.options_cache[cache_key]
        machines=[];processes=[];filaments=[];canon=canonical(model)
        for key,row in self.items.items():
            if row['kind']!='machine' or row['value'].get('instantiation') in ('false',False):continue
            if 'nozzle' not in row['name'].lower():continue
            try:d=self.resolve(key)
            except ValueError:continue
            if canonical(d.get('printer_model',''))==canon:
                machines.append(dict(id=key,name=row['name'],nozzles=d.get('nozzle_diameter',[])))
        machines.sort(key=lambda x:('0.4 nozzle' not in x['name'].lower(),x['name']))
        selected=next((m for m in machines if m['id']==machine_id),machines[0] if machines else None)
        if selected:
            mid=selected['id'];machine=self.resolve(mid);vendor=self.items[mid]['vendor'];mname=machine['name'];default=machine.get('default_print_profile','')
            for key,row in self.items.items():
                if row['kind'] not in ('process','filament') or row['value'].get('instantiation') in ('false',False) and row['name']!=default:continue
                if row['vendor']!=vendor or row.get('library') and row['kind']!='filament':continue
                try:d=self.resolve(key)
                except ValueError:continue
                compatibles=d.get('compatible_printers',[])
                if isinstance(compatibles,str):compatibles=[compatibles]
                name=row['name'];ok=mname in compatibles or (name==default and not compatibles)
                if row['kind']=='filament' and not compatibles:
                    # Generic profiles without a condition are vendor-neutral defaults.
                    ok=not name.startswith('fdm_') and bool(d.get('filament_type')) and (condition_ok(d.get('compatible_printers_condition'),machine) if row.get('library') else not d.get('compatible_printers_condition'))
                elif row.get('library'):ok=False
                if ok:
                    dest=processes if row['kind']=='process' else filaments
                    entry=dict(id=key,name=name,material=(d.get('filament_type') or [''])[0])
                    if row.get('library'):entry['generic']=True
                    # 028: color por defecto del spool (si el perfil lo trae) para la vista previa de Colores por pieza.
                    if row['kind']!='process':
                        colour=d.get('default_filament_colour');colour=(colour[0] if isinstance(colour,list) and colour else colour) or ''
                        if isinstance(colour,str) and len(colour)==7 and colour.startswith('#'):entry['color']=colour
                    dest.append(entry)
            processes.sort(key=lambda p:(p['name']!=default,not re.match(r'0\.20 ?mm Standard',p['name']),p['name']))
            preferred=machine.get('default_filament_profile') or [];preferred={preferred} if isinstance(preferred,str) else set(preferred)
            for f in filaments:
                if f['name'] in preferred:f['preferred']=True
            # 043: los genéricos de la biblioteca van después de los de la marca: el perfil por defecto sigue siendo el de siempre.
            filaments.sort(key=lambda p:(p['name'] not in preferred,bool(p.get('generic')),not p['name'].startswith('Generic PLA @'),not re.search(r'\bPLA Basic\b',p['name']),p['material']!='PLA',p['name']))
        if selected:
            value=self.resolve(selected['id']);points=[list(map(float,v.split('x'))) for v in value.get('printable_area',['0x0','220x220'])];selected['bed']=[max(p[i] for p in points)-min(p[i] for p in points) for i in (0,1)]+[float(value.get('printable_height','220'))];selected['bedPolygon']=points;selected['bedTexture']=self.bed_texture(selected['id'],value);selected['bedModel']=self.bed_model(selected['id'],value)
        result=dict(machines=machines,processes=processes,filaments=filaments,machine=selected,source=official_source(selected and self.items[selected['id']]['vendor']));self.options_cache[cache_key]=result;return result

    def model_file(self,uid,value):
        vendor=self.items[uid]['vendor'];return ROOT/'catalog'/vendor/'machine'/(str(value.get('printer_model',''))+'.json')

    def model_bed_type(self,uid,value):
        path=self.model_file(uid,value)
        try:kind=json.loads(path.read_text(encoding='utf8')).get('default_bed_type','')
        except (OSError,ValueError):return ''
        # La resina epoxi de Creality no existe en el motor: es una placa lisa caliente.
        return 'High Temp Plate' if kind=='Epoxy Resin Plate' else kind

    def bed_model(self,uid,value):
        """030: modelo 3D de la cama del perfil (forma real de la placa), el mismo STL que dibuja Orca."""
        vendor=self.items[uid]['vendor'];model=str(value.get('printer_model',''));names=[];model_path=ROOT/'catalog'/vendor/'machine'/(model+'.json')
        if model_path.is_file():names.append(json.loads(model_path.read_text(encoding='utf8')).get('bed_model',''))
        names.append(value.get('bed_model',''))
        for name in names:
            path=next((q/vendor/name for q in (ENGINE_PROFILES,OFFICIAL_BEDS) if (q/vendor/name).is_file()),None) if name and Path(name).name==name and name.lower().endswith('.stl') else None
            if path:
                token=bed_model_token(vendor,name);BED_MODELS[token]=path;return '/slicer-assets/bedmodel_'+token+'.stl'
        return None

    def bed_texture(self,uid,value):
        vendor=self.items[uid]['vendor'];model=str(value.get('printer_model',''));index_path=ROOT/'bed_assets'/'index.json'
        if not index_path.is_file():return None
        index=json.loads(index_path.read_text(encoding='utf8'));names=[];model_path=ROOT/'catalog'/vendor/'machine'/(model+'.json')
        if model_path.is_file():names.append(json.loads(model_path.read_text(encoding='utf8')).get('bed_texture',''))
        names.extend([value.get('bed_texture',''),model+'_texture.svg'])
        for name in names:
            file=index.get(vendor+'/'+name)
            if file:return '/slicer-assets/bed_'+file
        return None

    def file_differences(self,process_id,source,lang='es'):
        """035: ajustes del archivo que no se usarán porque manda el perfil oficial (o el personal elegido)."""
        from settings_editor import schema
        from official_names import name
        process_id=self.current_id(process_id)
        process=self.item(process_id,'process');vendor=self.items[process_id]['vendor'];rows=[]
        one=lambda v:str(v[0] if isinstance(v,list) and v else v)
        for f in schema('process'):
            if f['key'] not in PORTABLE or source.get(f['key']) in (None,'',[]) or f['key'] not in process:continue
            a,b=one(source[f['key']]),one(process[f['key']])
            if machine_settings.same(a.rstrip('%'),b.rstrip('%')):continue
            show=lambda v:name(f['names'][v],vendor,lang) if v in f['names'] else {'0':'✗','1':'✓'}.get(v,v) if f['kind']=='bool' else (v+' '+f['unit']).strip() if f['unit'] and not v.endswith('%') else v
            rows.append(dict(key=f['key'],label=name(f['official'],vendor,lang) if f['key']!='support_type' else name('Support',vendor,lang)+': '+name('Type',vendor,lang),file=show(a),profile=show(b)))
        return rows

    @catalog_locked
    def layout(self,model,machine_id,process_id,source=None,keep_design=False,machine_values=None,once=None):
        """Ajustes de proceso+máquina que afectan la disposición (torre, soportes, borde), con la misma
        precedencia que settings(): proceso < diseño portable del archivo < máquina < perfil personal."""
        options=self.options(model,machine_id)
        if machine_id not in {v['id'] for v in options['machines']}:raise ValueError('El perfil de máquina no corresponde a la impresora seleccionada')
        if process_id not in {v['id'] for v in options['processes']}:raise ValueError('El proceso no corresponde al perfil de máquina')
        merged=dict(self.item(process_id,'process'))
        if source and keep_design:
            for key in PORTABLE:
                if key in source:merged[key]=source[key]
        merged.update(machine_settings.apply(self.item(machine_id,'machine'),machine_values or {}))
        if process_id in self.personal:merged.update(validate('process',self.personal[process_id]['values'],self.item(self.personal[process_id]['base'],'process')))
        if once:merged.update(validate('process',once,merged))
        from tower_layout import layout
        return layout(merged)
    def settings(self,model,machine_id,process_id,filament_ids,colors,source=None,keep_design=False,bed_type=None,once=None,active=None,machine_values=None,cover=None):
        machine_id=self.current_id(machine_id);process_id=self.current_id(process_id);filament_ids=[self.current_id(i) for i in filament_ids]
        options=self.options(model,machine_id)
        if machine_id not in {v['id'] for v in options['machines']}:raise ValueError('El perfil de máquina no corresponde a la impresora seleccionada')
        if process_id not in {v['id'] for v in options['processes']}:raise ValueError('El proceso no corresponde al perfil de máquina')
        if not filament_ids or len(filament_ids)>32:raise ValueError('Selecciona materiales para los slots')
        allowed={v['id'] for v in options['filaments']}
        if any(v not in allowed for v in filament_ids):raise ValueError('El material no corresponde al perfil de máquina')
        machine=machine_settings.apply(self.item(machine_id,'machine'),machine_values or {});process=self.item(process_id,'process');materials=[self.item(i,'filament') for i in filament_ids]
        # 027: ajustes «solo para esta impresión»: se validan como los del editor y no se guardan en ningún perfil.
        once=once if isinstance(once,dict) else {}
        once_process=validate('process',once.get('process') or {},process)
        once_filaments={}
        for slot,values in (once.get('filaments') or {}).items():
            try:i=int(slot)
            except (TypeError,ValueError):raise ValueError('Slot no válido en los ajustes de esta impresión')
            if 0<=i<len(materials) and values:
                once_filaments[i]=values;materials[i]=dict(materials[i],**validate('filament',values,materials[i]))
        merged=dict(process)
        if source and keep_design:
            for key in PORTABLE:
                if key in source:merged[key]=source[key]
        for key,value in OFFICIAL_DEFAULTS.get(self.items[machine_id]['vendor'],{}).items():
            if key not in machine:merged.setdefault(key,value)
        merged.update(machine) # Destination G-code and limits always win.
        keys=set().union(*(m.keys() for m in materials))
        for key in keys:
            if key in ('name','inherits','type','from','setting_id','instantiation','compatible_printers','compatible_printers_condition','compatible_prints','compatible_prints_condition','filament_settings_id'):continue
            default='nil' if FILAMENT_NULLABLE.match(key) else FILAMENT_DEFAULTS.get(key)
            values=[m.get(key,[default]) for m in materials]
            if any(key not in m for m in materials) and default is None:continue
            if all(isinstance(v,list) for v in values):merged[key]=[v[0] if v else '' for v in values]
        # Explicit saved process edits win over the source project's portable defaults.
        if process_id in self.personal:merged.update(validate('process',self.personal[process_id]['values'],self.item(self.personal[process_id]['base'],'process')))
        merged.update(once_process)
        nozzle_variants.apply(merged,machine,process,materials)
        # Orca's command line does not apply the printer's default plate: without curr_bed_type it slices
        # every job for "Cool Plate" and its bed temperature (35 °C for PLA). Precedence: the plate the user
        # chose in their print settings, then the destination printer's plate, then the source project's,
        # then a textured PEI plate (what Orca's own Creator 5 Pro project uses when the profile names none).
        from settings_editor import PLATE_TEMPS
        personal=self.personal.get(process_id,{}).get('values',{})
        bed_type=next((v for v in (bed_type,(once.get('process') or {}).get('curr_bed_type'),personal.get('curr_bed_type'),machine.get('default_bed_type'),self.model_bed_type(machine_id,machine),(source or {}).get('curr_bed_type')) if v in PLATE_TEMPS),'Textured PEI Plate')
        merged['curr_bed_type']=bed_type
        def plate_temps(key):
            return [(m.get(key) or [''])[0] if isinstance(m.get(key),list) else str(m.get(key,'')) for m in materials]
        def number(v,default=0.):
            try:return float(str(v).rstrip('%'))
            except (TypeError,ValueError):return default
        # Checks shown before sending; nothing is changed by them.
        warnings=[]
        machine_retraction=number((machine.get('retraction_length') or ['0'])[0] if isinstance(machine.get('retraction_length'),list) else machine.get('retraction_length'))
        for i,m in enumerate(materials):
            value=(m.get('filament_retraction_length') or ['nil'])[0] if isinstance(m.get('filament_retraction_length'),list) else m.get('filament_retraction_length','nil')
            length=machine_retraction if str(value).lower() in ('nil','') else number(value)
            if length>3:warnings.append(dict(slot=i+1,kind='retraction',text='T%d · %s: retracción de %g mm (la impresora usa %g mm). Más de 3 mm en extrusión directa suele atascar la boquilla o dejar huecos; revisa «Retracción del material» en el perfil de filamento.'%(i+1,m['name'],length,machine_retraction)))
        # 044: comprobado con el motor: con «Flush into this object» un proyecto pintado sale de un solo color (0 g del otro filamento).
        if str(merged.get('flush_into_objects','0')).strip('[]\'"') in ('1','true') and len(active or [])>1:warnings.append(dict(slot=0,kind='flush-objects',text='«Purgar en este objeto» está activado: Orca usa la pieza entera para purgar y deja de imprimir sus colores distintos (zonas pintadas o piezas de otro slot); con un solo filamento tampoco hace torre de purga. Desactívalo en Ajustes de impresión → Multimaterial si la pieza lleva varios colores.'))
        bed_key=PLATE_TEMPS[bed_type]
        for i,(m,t,t0) in enumerate(zip(materials,plate_temps(bed_key),plate_temps(bed_key+'_initial_layer'))):
            if number(t)<=0 or number(t0)<=0:warnings.append(dict(slot=i+1,kind='plate',text='T%d · %s: el perfil no admite la placa «%s» (temperatura 0). Elige otra placa en Ajustes de impresión.'%(i+1,m['name'],bed_type)))
        bed_report=dict(warnings=warnings,bedType=bed_type,bedTemps=plate_temps(PLATE_TEMPS[bed_type]),bedTempsInitial=plate_temps(PLATE_TEMPS[bed_type]+'_initial_layer'))
        merged.update(filament_colour=colors,filament_settings_id=[m['name'] for m in materials],printer_settings_id=machine['name'],print_settings_id=process['name'],inherits='')
        for key in ('post_process','post_process_script'):merged.pop(key,None)
        for key in list(merged):
            if key.startswith('print_host') or key in ('host_type','api_key','printhost_apikey','printhost_user','printhost_password'):merged.pop(key,None)
        engine_placeholders(merged,[m for i,m in enumerate(materials) if not active or i+1 in active] or materials,cover)
        points=[list(map(float,v.split('x'))) for v in machine.get('printable_area',['0x0','220x220'])]
        bed=[max(p[i] for p in points)-min(p[i] for p in points) for i in (0,1)]+[float(machine.get('printable_height','220'))]
        # Basic dimensions shown to the user; Orca performs its own exact polygon checks.
        once_report=dict(onceOnly=dict(process=sorted(once_process),filaments={str(i+1):sorted(v) for i,v in once_filaments.items()})) if once_process or once_filaments else {}
        return merged,bed,dict(**once_report,machine=machine['name'],process=process['name'],materials=[m['name'] for m in materials],transferred=sorted(PORTABLE&set(source or {})) if keep_design else [],**bed_report)
