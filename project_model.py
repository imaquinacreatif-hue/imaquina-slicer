# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
import face_properties
"""3MF geometry, production components, materials and effective source settings."""
import json, math, posixpath, re, struct, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from mesh_io import Triples,MappedVertices,parse_model,parse_xml
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
P='http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
IDENTITY=(1,0,0,0,1,0,0,0,1,0,0,0)

def xml(data):
    # 054: tolera prefijos sin declarar que Orca y los programas de cada marca aceptan.
    return parse_xml(data)

def transform(point,m):
    return [point[0]*m[k]+point[1]*m[3+k]+point[2]*m[6+k]+m[9+k] for k in range(3)]

def matrix(text):
    m=tuple(map(float,text.split())) if text else IDENTITY
    if len(m)!=12 or not all(math.isfinite(v) for v in m):raise ValueError('Transformación 3MF no válida')
    return m

def filament_slot(value,inherited=1):
    """Orca/Prusa part extruder 0 means inherit; physical slots start at one."""
    if value is None:return inherited
    try:
        if not isinstance(value,(str,int)) or isinstance(value,bool):raise ValueError()
        value=int(value)
    except (TypeError,ValueError):raise ValueError('Asignación de filamento no válida')
    if value==0:return inherited
    if not 1<=value<=32:raise ValueError('Asignación de filamento fuera de rango')
    return value

def load(path,progress=None):
    path=Path(path);parts=[];settings={};painted=False;source_pauses=[];plates=[];pause_by_plate={};plate_members={}
    if path.suffix.lower()=='.3mf':
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()):raise ValueError('Entradas duplicadas en 3MF')
            if 'Metadata/project_settings.config' in z.namelist():
                try:
                    candidate=json.loads(z.read('Metadata/project_settings.config'))
                    settings=candidate if isinstance(candidate,dict) else {}
                except (ValueError,UnicodeError):settings={}
            if not settings and 'Metadata/Slic3r_PE.config' in z.namelist():
                raw=z.read('Metadata/Slic3r_PE.config').decode('utf8',errors='replace')
                pairs={line.split('=',1)[0].strip('; #'):line.split('=',1)[1].strip() for line in raw.splitlines() if '=' in line}
                settings={k:pairs[k] for k in ('layer_height','printer_model') if k in pairs}
                for key in ('filament_colour','filament_type'):
                    if key in pairs:settings[key]=[v.strip(' "') for v in pairs[key].split(';') if v.strip(' "')]
            if 'Metadata/custom_gcode_per_layer.xml' in z.namelist():
                pause_tree=xml(z.read('Metadata/custom_gcode_per_layer.xml'))
                for layer in pause_tree.iter('layer'):
                    owner=next((plate for plate in pause_tree.findall('plate') if layer in list(plate)),None)
                    pause_plate=owner.find('plate_info').get('id','1') if owner is not None and owner.find('plate_info') is not None else '1'

                    if layer.get('type')=='1' or (layer.get('type') is None and layer.get('gcode')=='M601'):
                        height=float(layer.get('top_z','nan'))
                        if math.isfinite(height) and height>=0:
                            source_pauses.append(height);pause_by_plate.setdefault(pause_plate,[]).append(height)
            names={};slots={};object_slots={};roles={};part_settings={}
            if 'Metadata/model_settings.config' in z.namelist():
                meta=xml(z.read('Metadata/model_settings.config'))
                for ordinal,plate in enumerate(meta.findall('plate'),1):
                    md={e.get('key'):e.get('value') for e in plate.findall('metadata')}
                    pid=md.get('plater_id',str(ordinal))
                    if any(p['id']==pid for p in plates):raise ValueError('Identificadores de placa duplicados')
                    plates.append(dict(id=pid,name=md.get('plater_name') or 'Placa '+pid))
                    for instance in plate.findall('model_instance'):
                        fields={e.get('key'):e.get('value') for e in instance.findall('metadata')}
                        key=(fields.get('object_id'),fields.get('instance_id','0'))
                        if key in plate_members:raise ValueError('Una instancia pertenece a varias placas')
                        plate_members[key]=pid
                for obj in meta.findall('object'):
                    md={e.get('key'):e.get('value') for e in obj.findall('metadata')}
                    object_slots[obj.get('id')]=md.get('extruder')
                    for part in obj.findall('part'):
                        md={e.get('key'):e.get('value') for e in part.findall('metadata')}
                        roles[(obj.get('id'),part.get('id'))]=part.get('subtype','normal_part')
                        part_settings[(obj.get('id'),part.get('id'))]={k:v for k,v in md.items() if k in {'layer_height','wall_loops','top_shell_layers','bottom_shell_layers','sparse_infill_density','sparse_infill_pattern','enable_support','support_threshold_angle'}}
                        names[(obj.get('id'),part.get('id'))]=md.get('name','Pieza '+part.get('id'))
                        slots[(obj.get('id'),part.get('id'))]=md.get('extruder')
            models={}
            def model(name):
                name=posixpath.normpath(name.lstrip('/'))
                if name not in models:models[name]=parse_model(z,name,progress)
                return models[name]
            rootname='3D/3dmodel.model'
            if '_rels/.rels' in z.namelist():
                rel=xml(z.read('_rels/.rels'));rootname=next((e.get('Target').lstrip('/') for e in rel if e.get('Type','').endswith('/3dmodel')),rootname)
            objects,build,factor=model(rootname)
            def visit(name,oid,chain,parent,stack,slot=1,plate_id='1',instance_key='root'):
                nonlocal painted
                key=(name,oid)
                if key in stack or len(stack)>256:raise ValueError('Componentes 3MF cíclicos')
                objs,items,scale=model(name)
                if oid not in objs:raise ValueError('Objeto 3MF no encontrado')
                obj=objs[oid]
                current_slot=filament_slot(slots.get((parent,oid)),filament_slot(object_slots.get(oid) if name==rootname else None,slot))
                if obj['vertices'] and obj['triangles']:
                    matrices=([(scale,0,0,0,scale,0,0,0,scale,0,0,0)] if scale!=1 else [])+chain
                    verts=MappedVertices(obj['vertices'],matrices)
                    selected=current_slot;attrs=obj['triangle_attributes'];painted=painted or face_properties.has_color(obj)
                    parts.append(dict(id=str(len(parts)),objectId=oid,role=roles.get((parent,oid),'normal_part'),name=names.get((parent,oid),obj.get('name') or 'Pieza '+oid),slot=int(selected),group=str(parent),plate=plate_id,instanceKey=instance_key,vertices=verts,triangles=obj['triangles'],triangle_attributes=attrs,settings=part_settings.get((parent,oid),{})))
                for comp in obj['components']:
                    target=comp.get('{'+P+'}path',name)
                    if not target.startswith('/') and target!=name:target=posixpath.join(posixpath.dirname(name),target)
                    visit(target.lstrip('/'),comp.get('objectid'),[matrix(comp.get('transform'))]+chain,oid,stack+[key],current_slot,plate_id,instance_key)
            instances={}
            for item in build:
                oid=item.get('objectid');number=instances.get(oid,0);instances[oid]=number+1
                pid=plate_members.get((oid,str(number)))
                if pid is None:
                    pid=(plates[0]['id'] if plates else '1') if len(plates)<=1 else 'unassigned'
                    if pid=='unassigned' and not any(p['id']==pid for p in plates):plates.append(dict(id=pid,name='Fuera de las placas'))
                if item.get('printable','1') not in ('0','false'):visit(rootname,oid,[matrix(item.get('transform'))],oid,[],1,pid,oid+':'+str(number))
    elif path.suffix.lower()=='.stl':
        import re
        verts=Triples();tri=Triples(kind='I')
        with path.open('rb') as stream:
            header=stream.read(84)
            binary=len(header)>=84 and 84+struct.unpack_from('<I',header,80)[0]*50==path.stat().st_size
            if binary:
                for i in range(struct.unpack_from('<I',header,80)[0]):
                    record=stream.read(50)
                    for j in range(3):verts.values.extend(struct.unpack_from('<fff',record,12+j*12))
                    tri.values.extend((i*3,i*3+1,i*3+2))
            else:
                stream.seek(0)
                for line in stream:
                    for match in re.finditer(rb'vertex\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)',line):verts.values.extend(float(v) for v in match.groups())
                for i in range(0,len(verts)-2,3):tri.values.extend((i,i+1,i+2))
        parts=[dict(id='0',objectId='1',name=path.stem,slot=1,vertices=verts,triangles=tri)]
    elif path.suffix.lower()=='.obj':
        verts=Triples();tri=Triples(kind='I')
        with path.open('r',encoding='utf8',errors='replace') as source:
            for line in source:
                items=line.split()
                if items and items[0]=='v':verts.values.extend(map(float,items[1:4]))
                if items and items[0]=='f':
                    ids=[int(v.split('/')[0]) for v in items[1:]];ids=[v-1 if v>0 else len(verts)+v for v in ids]
                    if any(i<0 or i>=len(verts) for i in ids):raise ValueError('Cara OBJ fuera de rango')
                    for i in range(1,len(ids)-1):tri.values.extend((ids[0],ids[i],ids[i+1]))
        parts=[dict(id='0',objectId='1',name=path.stem,slot=1,vertices=verts,triangles=tri)]
    if not parts or not any(p['triangles'] for p in parts):raise ValueError('No se encontró geometría imprimible')
    bounds=[[math.inf]*3,[-math.inf]*3]
    for part in parts:
        part['bounds']=[[math.inf]*3,[-math.inf]*3]
        import mesh_io
        fast=mesh_io.coords(part['vertices'])
        if fast is not None:    # 063: con numpy; mismo resultado que el recorrido de abajo
            import numpy as np
            if len(fast):
                if not np.isfinite(fast).all():raise ValueError('Coordenadas de modelo no válidas')
                lo=fast.min(0);hi=fast.max(0);part['bounds']=[[float(x) for x in lo],[float(x) for x in hi]]
                if part.get('role','normal_part')=='normal_part':
                    for k in range(3):bounds[0][k]=min(bounds[0][k],part['bounds'][0][k]);bounds[1][k]=max(bounds[1][k],part['bounds'][1][k])
            continue
        for v in part['vertices']:
            for k in range(3):part['bounds'][0][k]=min(part['bounds'][0][k],v[k]);part['bounds'][1][k]=max(part['bounds'][1][k],v[k])
            if len(v)!=3 or not all(math.isfinite(n) for n in v):raise ValueError('Coordenadas de modelo no válidas')
            if part.get('role','normal_part')=='normal_part':
                for k in range(3):bounds[0][k]=min(bounds[0][k],v[k]);bounds[1][k]=max(bounds[1][k],v[k])
    if not all(math.isfinite(v) for v in bounds[0]+bounds[1]):raise ValueError('El proyecto no contiene piezas imprimibles')
    painted=any(p.get('role','normal_part')=='normal_part' and face_properties.has_color(p) for p in parts)
    colors=settings.get('filament_colour') or ['#34d9b5'];types=settings.get('filament_type') or ['PLA']
    import re
    for p in parts:
        if not 1<=p['slot']<=32:raise ValueError('Asignación de filamento fuera de rango')
        color=colors[(p['slot']-1)%len(colors)]
        from paint_mapping import zones
        p['paintZones']=zones(p,colors)
        p['color']=color if re.fullmatch('#[a-fA-F0-9]{6}',str(color)) else '#34d9b5'
    if not plates:plates=[dict(id='1',name='Placa 1')]
    for part in parts:part.setdefault('plate',plates[0]['id'])
    for plate in plates:
        rows=[p for p in parts if p['plate']==plate['id'] and p.get('role','normal_part')=='normal_part']
        plate['partIds']=[p['id'] for p in parts if p['plate']==plate['id']]
        plate['printableParts']=len(rows)
        plate['bounds']=[[min(p['bounds'][0][k] for p in rows) for k in range(3)],[max(p['bounds'][1][k] for p in rows) for k in range(3)]] if rows else [[0,0,0],[0,0,0]]
        plate['dimensions']=[plate['bounds'][1][k]-plate['bounds'][0][k] for k in range(3)]
        plate['sourcePauses']=pause_by_plate.get(plate['id'],source_pauses if len(plates)==1 else [])
    return dict(plates=plates,parts=parts,bounds=bounds,dimensions=[bounds[1][k]-bounds[0][k] for k in range(3)],settings=settings,painted=painted,
                sourcePauses=source_pauses,sourceModel=settings.get('printer_model','Sin perfil de máquina'),colors=colors,materials=types)

# 064: lo que cambia un modificador (para decir en la lista de objetos qué tipo es).
TWEAK_KEYS=('sparse_infill_density','sparse_infill_pattern','wall_loops','top_shell_layers','bottom_shell_layers','layer_height','extruder','enable_support','infill_wall_overlap','fuzzy_skin','ironing_type','seam_position')
def summary(data,meshes=True):
    parts=[]
    for p in data['parts']:
        parts.append(dict(id=p['id'],name=p['name'],slot=p['slot'],color=p['color'],role=p.get('role','normal_part'),paintZones=p.get('paintZones',[]),group=p.get('group','root'),plate=p.get('plate','1'),instanceKey=p.get('instanceKey'),**(dict(tweaks={k:v for k,v in (p.get('settings') or {}).items() if k in TWEAK_KEYS}) if p.get('role','normal_part')!='normal_part' and p.get('settings') else {}),**(dict(vertices=list(p['vertices']),indices=[i for t in p['triangles'] for i in t]) if meshes else {}),facets=len(p['triangles'])))
    import mezclas  # 057: mezclas de colores del archivo (Snapmaker Orca)
    mix=mezclas.parse(data['settings'].get('mixed_filament_definitions')) if isinstance(data.get('settings'),dict) else []
    return dict(mixes=[dict(row=r['row'],ids=r['ids'],weights=r['weights'],stable=r['stable']) for r in mix],mixGradientMode=str((data.get('settings') or {}).get('mixed_filament_gradient_mode','0')),plates=data.get('plates',[]),parts=parts,bounds=data['bounds'],dimensions=data['dimensions'],sourceModel=data['sourceModel'],colors=data['colors'],materials=data['materials'],painted=data['painted'],layerHeight=data['settings'].get('layer_height'),sourcePauses=data.get('sourcePauses',[]))

def select_plate(data,plate_id=None):
    plates=data.get('plates') or [dict(id='1',name='Placa 1',partIds=[p['id'] for p in data['parts']],bounds=data['bounds'],dimensions=data['dimensions'],sourcePauses=data.get('sourcePauses',[]))]
    if plate_id is None:
        if len(plates)>1:raise ValueError('Selecciona una placa antes de laminar; las placas no se combinarán')
        plate=plates[0]
    else:
        if not isinstance(plate_id,str):raise ValueError('Identificador de placa no válido')
        plate=next((p for p in plates if p['id']==plate_id),None)
        if plate is None:raise ValueError('La placa seleccionada no pertenece al proyecto')
    rows=[p for p in data['parts'] if p['id'] in plate['partIds']]
    if not any(p.get('role','normal_part')=='normal_part' for p in rows):raise ValueError('La placa seleccionada está vacía')
    return dict(data,parts=rows,bounds=plate['bounds'],dimensions=plate['dimensions'],sourcePauses=plate.get('sourcePauses',[]),selectedPlate=plate['id'],plateName=plate['name'],painted=any(p.get('role','normal_part')=='normal_part' and face_properties.has_color(p) for p in rows))

def resized(data,dimensions):
    if dimensions is None:return data
    if not isinstance(dimensions,list) or len(dimensions)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in dimensions):raise ValueError('Dimensiones XYZ no válidas')
    ratios=[dimensions[i]/data['dimensions'][i] if data['dimensions'][i]>0 else 1 for i in range(3)]
    mid=[(data['bounds'][0][i]+data['bounds'][1][i])/2 for i in range(3)]
    m=(ratios[0],0,0,0,ratios[1],0,0,0,ratios[2],mid[0]*(1-ratios[0]),mid[1]*(1-ratios[1]),mid[2]*(1-ratios[2]))
    result=dict(data);result['sourcePauses']=[height*ratios[2]+m[11] for height in data.get('sourcePauses',[])];result['parts']=[dict(p,vertices=MappedVertices(p['vertices'],[m])) for p in data['parts']];result['dimensions']=list(dimensions);result['bounds']=[[mid[i]-dimensions[i]/2 for i in range(3)],[mid[i]+dimensions[i]/2 for i in range(3)]]
    return result

def bed_origin(settings):
    points=[list(map(float,v.split('x'))) for v in settings.get('printable_area') or ['0x0']]
    return [min(0.,min(p[i] for p in points)) for i in (0,1)]+[0.]
def _region_faces(paint_regions,part_id):
    """065: pintado por región — {índice de triángulo original: slot destino} para una pieza.
    Solo las regiones con un slot elegido (>0); una región pendiente no toca la pintura original.
    Aditivo: sin regiones (dict vacío/None) el resultado es idéntico (regresión 0 diferencias)."""
    out={}
    for r in (paint_regions or {}).get(part_id) or []:
        slot=r.get('slot') if isinstance(r,dict) else None
        if not slot or not (1<=int(slot)<=32):continue
        for j in (r.get('faces') or []):out[int(j)]=int(slot)
    return out

def write_project(data,destination,settings,mapping,bed,progress=None,paint_mapping=None,workspace=False,save=False,paint_regions=None):
    """Stream a new multipart project; never construct millions of XML nodes in RAM.
    059: save=True (Guardar como) conserva la posición de cada objeto en su placa, no exige que quepa y nombra los objetos."""
    from xml.sax.saxutils import quoteattr
    supported={'normal_part','negative_part','modifier_part','support_enforcer','support_blocker','seam_position'}
    if any(p.get('role','normal_part') not in supported for p in data['parts']):raise ValueError('Tipo de modificador 3MF no reconocido')
    for part in data['parts']:face_properties.validate(part)
    if data['painted']:
        if paint_mapping is None:
            if len(settings.get('filament_colour',[]))<len(data['colors']) or any(mapping[p['id']]!=p['slot'] for p in data['parts']):raise ValueError('Para conservar la pintura por cara, mantén los slots de origen y configura todos sus materiales')
        else:
            if not isinstance(paint_mapping,dict):raise ValueError('Asignación de zonas de color no válida')
            count=len(settings.get('filament_colour',[]))
            import mezclas as _mezclas  # 073: una zona pintada puede usar una mezcla (slots count+1…count+nº de mezclas), igual que el cuerpo
            n_mix=len(_mezclas.parse(settings.get('mixed_filament_definitions'))) if settings.get('mixed_filament_definitions') else 0
            for p in data['parts']:
                if p.get('role','normal_part')!='normal_part':continue
                chosen=paint_mapping.get(p['id'],{})
                if not isinstance(chosen,dict):raise ValueError('Asignación de zonas de color no válida')
                for zone in p.get('paintZones',[]):
                    value=chosen.get(str(zone['slot']),zone['slot'])
                    if type(value) is not int or not 1<=value<=count+n_mix:raise ValueError('Asigna cada zona pintada a un slot disponible')
        if not any(any('paint_color' in a for a in (p.get('triangle_attributes',{}).values() if isinstance(p.get('triangle_attributes',{}),dict) else p.get('triangle_attributes',[]))) for p in data['parts']):raise ValueError('Propiedades de color por cara no reconocidas; no se eliminarán al convertir')
    dims=data['dimensions'];lo,hi=data['bounds']
    if not workspace and not save and any(dims[i]>bed[i]+.01 for i in range(3)):raise ValueError('La pieza no cabe en el volumen de la impresora seleccionada. Ajusta sus dimensiones.')
    if data.get('preservePlacement') and not save and any(lo[i]<-.01 or hi[i]>bed[i]+.01 for i in range(3)):raise ValueError('Hay objetos fuera de la cama o del volumen de impresión. Muévelos o ajusta su tamaño.')
    offset=[0,0,0] if data.get('preservePlacement') else [bed[0]/2-(hi[0]+lo[0])/2,bed[1]/2-(hi[1]+lo[1])/2,-lo[2]]
    workspace_plates=data.get('plates',[]) if workspace else [dict(id=data.get('selectedPlate','1'),name=data.get('plateName','Placa 1'),bounds=data['bounds'],dimensions=data['dimensions'],sourcePauses=data.get('sourcePauses',[]))]
    # 033: camas cuyo cero está en el centro (Adventurer, Guider): el plano del programa empieza en la esquina.
    origin=bed_origin(settings);offsets={};cols=math.ceil(math.sqrt(len(workspace_plates)))
    for index,plate in enumerate(workspace_plates):
        if not save and any(plate['dimensions'][i]>bed[i]+.01 for i in range(3)):raise ValueError('La placa '+plate['name']+' no cabe en el volumen de destino. Ajusta sus dimensiones.')
        if save:offsets[plate['id']]=[(index%cols)*bed[0]*1.2,-(index//cols)*bed[1]*1.2,0.0];continue  # rejilla de placas de Orca
        lo_p,hi_p=plate['bounds'];offsets[plate['id']]=[bed[0]/2-(lo_p[0]+hi_p[0])/2+(index%cols)*bed[0]*1.2,bed[1]/2-(lo_p[1]+hi_p[1])/2-(index//cols)*bed[1]*1.2,-lo_p[2]] if workspace else offset
    meta=ET.Element('config');groups={}
    for i,p in enumerate(data['parts'],1):groups.setdefault(p.get('instanceKey') or p.get('group','root'),[]).append((i,p))
    assemblies={};object_ids={}
    for j,(key,rows) in enumerate(groups.items(),len(data['parts'])+1):
        oid=str(j);object_ids[key]=oid;assembly=ET.SubElement(meta,'object',id=oid);assemblies[key]=assembly
        owner=next((p for _,p in rows if p.get('role','normal_part')=='normal_part'),rows[0][1])
        if save:ET.SubElement(assembly,'metadata',key='name',value=str(owner.get('objectName') or re.sub(r'\.(stl|obj|3mf)$','',str(owner.get('name') or 'Objeto'),flags=re.I)))
        ET.SubElement(assembly,'metadata',key='extruder',value=str(mapping[owner['id']]))
    total=sum(len(p['triangles']) for p in data['parts']);done=0
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as z:
        with z.open('3D/3dmodel.model','w',force_zip64=True) as out:
            chunks=[];length=0
            def emit(text):
                nonlocal chunks,length
                chunks.append(text);length+=len(text)
                if length>=131072:out.write(''.join(chunks).encode('utf8'));chunks=[];length=0
            emit('<?xml version="1.0" encoding="UTF-8"?><model xmlns="'+NS+'" unit="millimeter"><metadata name="Application">OrcaSlicer-2.5.3</metadata><metadata name="BambuStudio:3mfVersion">1</metadata><resources>')
            for i,p in enumerate(data['parts'],1):
                emit('<object id="'+str(i)+'" type="model"><mesh><vertices>')
                for v in p['vertices']:emit('<vertex x="'+format(v[0],'.9g')+'" y="'+format(v[1],'.9g')+'" z="'+format(v[2],'.9g')+'"/>')
                emit('</vertices><triangles>');attrs=p.get('triangle_attributes',{})
                regions=_region_faces(paint_regions,p['id'])
                for j,t in enumerate(p['triangles']):
                    extra=attrs.get(j,{}) if isinstance(attrs,dict) else attrs[j] if attrs else {}
                    if p.get('role','normal_part')!='normal_part':extra={k:v for k,v in extra.items() if k!='paint_color'}
                    if 'paint_color' in extra and (paint_mapping is not None or regions):
                        from paint_mapping import remap,states
                        rslot=regions.get(j)
                        if rslot:  # 065: triángulo de una región pintada por el usuario → su slot elegido (el resto de su mapeo de zona se ignora para estas caras)
                            extra=dict(extra,paint_color=remap(extra['paint_color'],{s:rslot for s in states(extra['paint_color'])}))
                        elif paint_mapping is not None:
                            extra=dict(extra,paint_color=remap(extra['paint_color'],paint_mapping.get(p['id'],{})))
                    text=face_properties.serialize(extra)
                    emit('<triangle v1="'+str(t[0])+'" v2="'+str(t[1])+'" v3="'+str(t[2])+'"'+text+'/>')
                    if progress and j%32768==0:progress('geometry','Convirtiendo malla completa',20+int(60*(done+j)/max(1,total)))
                emit('</triangles></mesh></object>');done+=len(p['triangles'])
                part=ET.SubElement(assemblies[p.get('instanceKey') or p.get('group','root')],'part',id=str(i),subtype=p.get('role','normal_part'))
                own=p.get('settings',{})  # 058: un modificador puede llevar su propio filamento («extruder» en sus ajustes)
                for key,value in [('name',p['name'])]+([] if 'extruder' in own and p.get('role','normal_part')!='normal_part' else [('extruder',str(mapping[p['id']]) if p.get('role','normal_part')=='normal_part' else '0')])+list(own.items()):ET.SubElement(part,'metadata',key=key,value=value)
            for key,rows in groups.items():
                emit('<object id="'+object_ids[key]+'" type="model"><components>')
                for i,p in rows:emit('<component objectid="'+str(i)+'"/>')
                emit('</components></object>')
            emit('</resources><build>')
            for key,oid in object_ids.items():
                chosen_offset=[v+o for v,o in zip(offsets[groups[key][0][1].get('plate',workspace_plates[0]['id'])],origin)]
                emit('<item objectid="'+oid+'" transform="1 0 0 0 1 0 0 0 1 '+' '.join(format(v,'.9g') for v in chosen_offset)+'"/>')
            emit('</build></model>')
            if chunks:out.write(''.join(chunks).encode('utf8'))
        pauses=ET.Element('custom_gcodes_per_layer')
        for index,source_plate in enumerate(workspace_plates,1):
            plate=ET.SubElement(meta,'plate');ET.SubElement(plate,'metadata',key='plater_id',value=str(index));ET.SubElement(plate,'metadata',key='plater_name',value=source_plate['name'])
            for key,oid in object_ids.items():
                if groups[key][0][1].get('plate',source_plate['id'])!=source_plate['id']:continue
                instance=ET.SubElement(plate,'model_instance');ET.SubElement(instance,'metadata',key='object_id',value=oid);ET.SubElement(instance,'metadata',key='instance_id',value='0')
            heights=source_plate.get('sourcePauses',[])
            if heights:
                plate_pauses=ET.SubElement(pauses,'plate');ET.SubElement(plate_pauses,'plate_info',id=str(index))
                for height in sorted(set(heights)):ET.SubElement(plate_pauses,'layer',top_z=str(max(0,height-source_plate['bounds'][0][2])),type='1',extruder='0',color='',extra='',gcode=settings.get('machine_pause_gcode',''))
                ET.SubElement(plate_pauses,'mode',value='MultiAsSingle')
        if len(pauses):z.writestr('Metadata/custom_gcode_per_layer.xml',ET.tostring(pauses,encoding='utf-8'))
        if data.get('heightRanges'):  # 058: modificador de rango de altura (id = orden del objeto en el 3MF, desde 1)
            import anadidos
            z.writestr('Metadata/layer_config_ranges.xml',anadidos.ranges_xml(data['heightRanges'],{k:n for n,k in enumerate(object_ids,1)},settings.get('layer_height')))
        z.writestr('Metadata/model_settings.config',ET.tostring(meta,encoding='UTF-8',xml_declaration=True));z.writestr('Metadata/project_settings.config',json.dumps(settings,ensure_ascii=False))
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/></Types>')

def resize_workspace(data,dimensions):
    if dimensions is None:return data
    if not isinstance(dimensions,dict):raise ValueError('Dimensiones por placa no válidas')
    parts=[];plates=[]
    for plate in data['plates']:
        if not plate['printableParts']:
            plates.append(plate);continue
        chosen=resized(select_plate(data,plate['id']),dimensions.get(plate['id']))
        parts.extend(chosen['parts']);plates.append(dict(plate,bounds=chosen['bounds'],dimensions=chosen['dimensions'],sourcePauses=chosen['sourcePauses']))
    return dict(data,parts=parts,plates=plates)


# 028: separar una pieza en sus cuerpos (mallas sueltas), como «Separar» de Orca. Determinista e idéntico al visor
# (web/app.js splitGeometry): componentes por vértices compartidos, ordenados por su primer triángulo; ids «<id>#s<k>».
# mode 'objects' → cada cuerpo es un objeto propio; 'parts' → partes del mismo objeto. El archivo original no cambia.
SPLIT_MODES=('objects','parts')

def shell_components(triangles,vertices=None):
    tri=[tuple(t) for t in triangles]
    n=1+max((max(t) for t in tri),default=-1);parent=list(range(n))
    # Vértices con la misma posición (en float32, como la escena del visor) son el mismo punto: los STL repiten vértices.
    if vertices is not None:
        import struct
        first={}
        for i in range(min(n,len(vertices))):
            k=struct.pack('<3f',*vertices[i]);j=first.setdefault(k,i)
            if j!=i:parent[i]=j
    def find(a):
        while parent[a]!=a:parent[a]=parent[parent[a]];a=parent[a]
        return a
    for a,b,c in tri:
        ra,rb,rc=find(a),find(b),find(c)
        if rb!=ra:parent[rb]=ra
        rc=find(c)
        if rc!=ra:parent[rc]=ra
    order={};comps=[]
    for i,(a,_,_) in enumerate(tri):
        r=find(a)
        if r not in order:order[r]=len(comps);comps.append([])
        comps[order[r]].append(i)
    return comps

def split_shells(data,splits):
    if not splits:return data
    if not isinstance(splits,dict) or len(splits)>200:raise ValueError('Separación de piezas no válida')
    known={p['id']:p for p in data['parts']}
    for pid,mode in splits.items():
        if pid not in known:raise ValueError('La pieza a separar no pertenece al proyecto')
        if mode not in SPLIT_MODES:raise ValueError('Modo de separación no válido')
        if known[pid].get('role','normal_part')!='normal_part':raise ValueError('Solo se separan piezas imprimibles')
    from paint_mapping import zones
    colors=data.get('colors') or ['#34d9b5'];parts=[];replaced={}
    for p in data['parts']:
        mode=splits.get(p['id'])
        comps=shell_components(p['triangles'],p['vertices']) if mode else []
        if len(comps)<2:parts.append(p);continue
        attrs=p.get('triangle_attributes',{});is_dict=isinstance(attrs,dict);group_key=str(p.get('instanceKey') or p.get('group','root') or p['id'])
        ids=[]
        for k,comp in enumerate(comps):
            remap={};verts=[];tris=[];new_attrs={}
            for j,ti in enumerate(comp):
                t=p['triangles'][ti];row=[]
                for v in t:
                    if v not in remap:remap[v]=len(verts);verts.append(tuple(p['vertices'][v]))
                    row.append(remap[v])
                tris.append(tuple(row))
                a=attrs.get(ti) if is_dict else (attrs[ti] if ti<len(attrs) else None)
                if a:new_attrs[j]=a
            sub=dict(p,id=p['id']+'#s'+str(k),name=p['name']+' · '+str(k+1),vertices=verts,triangles=tris,triangle_attributes=new_attrs,splitOf=p['id'])
            # El primer cuerpo conserva la clave del objeto (con sus negativos y modificadores); los demás son objetos nuevos.
            if not p.get('instanceKey'):sub['group']=group_key  # sin grupo la clave era el id de la pieza: se conserva
            if mode=='objects' and k>0:
                if p.get('instanceKey'):sub['instanceKey']=group_key+'#s'+str(k)
                else:sub['group']=group_key+'#s'+str(k)
            sub['paintZones']=zones(sub,colors);parts.append(sub);ids.append(sub['id'])
        replaced[p['id']]=ids
    if not replaced:return data
    plates=[dict(pl,partIds=[x for pid in pl.get('partIds',[]) for x in replaced.get(pid,[pid])]) for pl in data.get('plates') or []]
    return dict(data,parts=parts,plates=plates)

_CLONE_ID=re.compile(r'k[0-9]{1,4}')
_PLATE_ID=re.compile(r'n[0-9]{1,3}')
def _plate_bounds(parts):
    lo=[math.inf]*3;hi=[-math.inf]*3
    for p in parts:
        if p.get('role','normal_part')!='normal_part':continue
        for v in p['vertices']:
            for k in range(3):
                if v[k]<lo[k]:lo[k]=v[k]
                if v[k]>hi[k]:hi[k]=v[k]
    if not math.isfinite(lo[0]):lo,hi=[0.0,0.0,0.0],[1.0,1.0,1.0]
    return [lo,hi],[hi[k]-lo[k] for k in range(3)]
def assign_plates(data,extra=None,moves=None):
    '''029: placas añadidas por el usuario y objetos movidos de placa. Igual que assignPlates en web/app.js:
    las placas del archivo conservan su encuadre; las añadidas se encuadran con sus objetos.'''
    extra=extra or [];moves=moves or {}
    if not extra and not moves:return data
    if not isinstance(extra,list) or len(extra)>50 or not isinstance(moves,dict) or len(moves)>500:raise ValueError('Placas no válidas')
    base=data.get('plates') or [dict(id='1',name='Placa 1',partIds=[p['id'] for p in data['parts']],bounds=data['bounds'],dimensions=data['dimensions'],sourcePauses=data.get('sourcePauses',[]))]
    plates=[dict(pl,partIds=list(pl.get('partIds',[]))) for pl in base];ids={pl['id'] for pl in plates};added=set()
    for x in extra:
        if not isinstance(x,dict) or not isinstance(x.get('id'),str) or not _PLATE_ID.fullmatch(x['id']) or x['id'] in ids:raise ValueError('Placa añadida no válida')
        name=str(x.get('name') or 'Placa')[:60];plates.append(dict(id=x['id'],name=name,partIds=[],sourcePauses=[]));ids.add(x['id']);added.add(x['id'])
    def key(p):return str(p.get('instanceKey') or p.get('group','root') or p['id'])
    keys={key(p) for p in data['parts']}
    for k,target in moves.items():
        if k not in keys:raise ValueError('El objeto movido de placa no pertenece al proyecto')
        if target not in ids:raise ValueError('La placa de destino no existe')
    for p in data['parts']:
        target=moves.get(key(p))
        if not target:continue
        for pl in plates:
            if p['id'] in pl['partIds']:pl['partIds'].remove(p['id'])
        next(pl for pl in plates if pl['id']==target)['partIds'].append(p['id'])
    parts=[dict(p,plate=moves[key(p)]) if key(p) in moves else p for p in data['parts']]
    by_id={p['id']:p for p in parts}
    for pl in plates:
        if pl['id'] in added:pl['bounds'],pl['dimensions']=_plate_bounds([by_id[i] for i in pl['partIds'] if i in by_id])
    return dict(data,plates=plates,parts=parts)
def clone_objects(data,clones):
    """029: «Duplicar» crea un objeto independiente (no una instancia): copia todas las partes del objeto origen
    (piezas, negativos, modificadores) con ids '<id>#<kN>' y clave '<clave>#<kN>', para que tenga sus propios colores,
    slots y pintura. Igual que cloneGeometry en web/app.js. El archivo original no cambia."""
    if not clones:return data
    if not isinstance(clones,list) or len(clones)>200:raise ValueError('Duplicados no válidos')
    parts=list(data['parts']);added={};seen=set()
    def key(p):return str(p.get('instanceKey') or p.get('group','root') or p['id'])
    for c in clones:
        if not isinstance(c,dict) or not isinstance(c.get('id'),str) or not _CLONE_ID.fullmatch(c['id']) or c['id'] in seen:raise ValueError('Duplicado no válido')
        seen.add(c['id']);src=str(c.get('source'));new_key=src+'#'+c['id']
        source=[p for p in parts if key(p)==src]
        if not source:raise ValueError('El objeto duplicado no pertenece al proyecto')
        for p in source:
            sub=dict(p,id=p['id']+'#'+c['id'],cloneOf=p['id'])
            if p.get('instanceKey'):sub['instanceKey']=new_key
            else:sub['group']=new_key
            parts.append(sub);added.setdefault(p['id'],[]).append(sub['id'])
    def expand(pid):return [pid]+[x for a in added.get(pid,[]) for x in expand(a)]
    plates=[dict(pl,partIds=[x for pid in pl.get('partIds',[]) for x in expand(pid)]) for pl in data.get('plates') or []]
    return dict(data,parts=parts,plates=plates)
