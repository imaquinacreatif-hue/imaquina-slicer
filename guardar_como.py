"""044: «Guardar como». Crea un archivo 3MF NUEVO con los cambios del proyecto abierto; el original no se toca nunca.

- Origen 3MF: se copia entrada por entrada y se añade Metadata/imaquina_espacio.json con todo el estado de edición
  (colores, tamaño, movimientos, copias, separaciones, placas…). Los colores elegidos se escriben también en
  project_settings.config para que otros programas muestren los mismos colores.
- Origen STL/OBJ: se convierte a un 3MF mínimo con la misma geometría (mismos ids de pieza) y se traducen las claves
  de objeto al formato 3MF («0» → «1:0»), para que los cambios sigan aplicándose igual.
- El archivo nuevo se registra como un proyecto más (aparece en Recientes) y se abre en su lugar.
Al reabrirlo, project_workspace.read usa ese estado si todavía no hay uno guardado para ese archivo e impresora.
"""
import json,re,uuid,zipfile,shutil
from pathlib import Path
from xml.sax.saxutils import quoteattr
import project_workspace,project_model,face_properties

EMBEDDED='Metadata/imaquina_espacio.json'
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
# Estado que no depende del modelo de impresora: se conserva aunque se abra para otra impresora.
GEOMETRY={'objectEdits','objectCopies','shellSplits','objectCuts','partOffsets','towerPos','towerPosByPlate','objectClones','extraPlates','objectPlates','keepDesign','keepDesignChosen'}
# Claves de objeto (no de pieza) que hay que traducir al pasar de STL/OBJ a 3MF.
OBJECT_KEYED=('objectEdits','objectPlates')

def clean_name(name,fallback):
    stem=Path(str(name or '').replace('\\','/')).name
    stem=re.sub(r'\.(3mf|stl|obj)$','',stem,flags=re.I)
    stem=re.sub(r'[<>:"/\\|?*\x00-\x1f]','',stem).strip(' .')[:120]
    return (stem or fallback)+'.3mf'

def _rename(value,mapping):
    """'0' → '1:0', '0#k1' → '1:0#k1' y las copias '<clave><sep><id>'; nunca toca otra cosa."""
    if not isinstance(value,str):return value
    for old,new in mapping.items():
        if value==old:return new
        for sep in ('#','~'):
            if value.startswith(old+sep):return new+value[len(old):]
    return value

def remap_keys(form,mapping):
    if not mapping:return form
    form=dict(form)
    for field in OBJECT_KEYED:
        if isinstance(form.get(field),dict):form[field]={_rename(k,mapping):v for k,v in form[field].items()}
    if isinstance(form.get('objectCopies'),list):form['objectCopies']=[dict(c,source=_rename(c.get('source'),mapping)) if isinstance(c,dict) else c for c in form['objectCopies']]
    if isinstance(form.get('objectClones'),list):form['objectClones']=[dict(c,source=_rename(c.get('source'),mapping)) if isinstance(c,dict) else c for c in form['objectClones']]
    if isinstance(form.get('objectCuts'),list):form['objectCuts']=[dict(c,key=_rename(c.get('key'),mapping)) if isinstance(c,dict) else c for c in form['objectCuts']]  # 048
    return form

def _write_minimal_3mf(data,destination):
    with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as z:
        with z.open('3D/3dmodel.model','w',force_zip64=True) as out:
            buf=[]
            def emit(text):
                buf.append(text)
                if len(buf)>4096:out.write(''.join(buf).encode('utf8'));buf.clear()
            emit('<?xml version="1.0" encoding="UTF-8"?><model xmlns="'+NS+'" unit="millimeter"><metadata name="Application">Imaquina Slicer</metadata><resources>')
            for i,p in enumerate(data['parts'],1):
                emit('<object id="'+str(i)+'" name='+quoteattr(str(p.get('name') or 'Pieza '+str(i)))+' type="model"><mesh><vertices>')
                for v in p['vertices']:emit('<vertex x="'+format(v[0],'.9g')+'" y="'+format(v[1],'.9g')+'" z="'+format(v[2],'.9g')+'"/>')
                emit('</vertices><triangles>')
                for t in p['triangles']:emit('<triangle v1="'+str(t[0])+'" v2="'+str(t[1])+'" v3="'+str(t[2])+'"/>')
                emit('</triangles></mesh></object>')
            emit('</resources><build>'+''.join('<item objectid="'+str(i)+'"/>' for i in range(1,len(data['parts'])+1))+'</build></model>')
            out.write(''.join(buf).encode('utf8'))
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/></Types>')
    def key(p):return str(p.get('instanceKey') or p.get('group','root') or p['id'])
    return {key(p):str(i)+':0' for i,p in enumerate(data['parts'],1)}

def _copy_3mf(source,destination,colors,state_text):
    with zipfile.ZipFile(source) as src,zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as dst:
        for info in src.infolist():
            if info.filename==EMBEDDED:continue
            if info.filename=='Metadata/project_settings.config' and colors:
                raw=src.read(info)
                try:
                    settings=json.loads(raw)
                    old=settings.get('filament_colour') if isinstance(settings,dict) else None
                    if isinstance(old,list) and old:
                        settings['filament_colour']=[colors[i] if i<len(colors) and isinstance(colors[i],str) and re.fullmatch('#[0-9a-fA-F]{6}',colors[i]) else c for i,c in enumerate(old)]
                        dst.writestr(info.filename,json.dumps(settings,ensure_ascii=False,indent=4));continue
                except (ValueError,UnicodeError):pass
                dst.writestr(info,raw);continue
            with src.open(info) as fin,dst.open(zipfile.ZipInfo(info.filename,date_time=info.date_time),'w',force_zip64=True) as fout:shutil.copyfileobj(fin,fout,1<<20)
        dst.writestr(EMBEDDED,state_text)

# 059: el archivo guardado lleva DENTRO la escena tal como se ve (posiciones, giros, tamaños, duplicados, copias, cortes,
# partes añadidas, rangos de altura, colores y slots), en el formato 3MF de Orca: cualquier programa lo abre con los cambios.
# Lo que no es geometría (impresora, perfiles, filamentos, colores) va además en imaquina_espacio.json.
SETTINGS_ONLY=('machine','process','filaments','colors','keepDesign','keepDesignChosen','towerPos','towerPosByPlate')
AUX=('Auxiliaries/',)  # fotos y descripción del diseño original

def bake(engines,printer,data,form,plate_dimensions,destination):
    import corte,anadidos,machine_settings
    from workflow import machine_bed
    from object_layout import place,key,inherit_assignments,part_offsets,validate_copies,COPY_SEPARATOR
    original=project_model.assign_plates(anadidos.add_parts(corte.cut_objects(project_model.clone_objects(project_model.split_shells(data,form.get('shellSplits')),form.get('objectClones')),form.get('objectCuts')),form.get('addedParts'),load=engines.model),form.get('extraPlates'),form.get('objectPlates'))
    machine_id=None;machine={};machine_values={}
    try:
        machine_id=engines.catalog.current_id(form.get('machine'))
        machine_values=engines.machine_values(printer['id'],machine_id,None)
        machine=machine_settings.apply(engines.catalog.item(machine_id,'machine'),machine_values)
    except Exception:pass
    bed=machine_bed(machine)[0] if machine.get('printable_area') else [max(220.0,original['dimensions'][0]),max(220.0,original['dimensions'][1]),max(220.0,original['dimensions'][2])]
    edits=form.get('objectEdits') if isinstance(form.get('objectEdits'),dict) else {}
    copies=form.get('objectCopies') or []
    all_keys={key(p) for p in original['parts']}
    copy_keys=set(validate_copies(copies,all_keys)) if copies else set()
    offsets=part_offsets(form.get('partOffsets'),{p['id'] for p in original['parts']})
    plates=original.get('plates') or [dict(id='1',name='Placa 1',partIds=[p['id'] for p in original['parts']],bounds=original['bounds'],dimensions=original['dimensions'],sourcePauses=original.get('sourcePauses',[]))]
    parts=[];out_plates=[]
    for plate in plates:
        if plate['id']=='unassigned' or not any(p['id'] in plate.get('partIds',[]) and p.get('role','normal_part')=='normal_part' for p in original['parts']):
            out_plates.append(dict(id=plate['id'],name=plate['name'],bounds=[[0,0,0],[1,1,1]],dimensions=[1,1,1],sourcePauses=[]));continue
        sel=project_model.resized(project_model.select_plate(dict(original,plates=plates),plate['id']),(plate_dimensions or {}).get(plate['id']))
        keys={key(p) for p in sel['parts']}
        plate_copies=[c for c in copies if c.get('source') in keys]
        plate_copy_keys={c['source']+COPY_SEPARATOR+c['id'] for c in plate_copies}
        try:placed=place(sel,bed,{k:v for k,v in edits.items() if k in keys or k in plate_copy_keys},plate_copies,offsets)
        except ValueError as e:
            if 'objetos imprimibles' in str(e):  # todos sus objetos se eliminaron
                out_plates.append(dict(id=plate['id'],name=plate['name'],bounds=[[0,0,0],[1,1,1]],dimensions=[1,1,1],sourcePauses=[]));continue
            raise
        parts.extend(dict(p,plate=plate['id']) for p in placed['parts'])
        out_plates.append(dict(id=plate['id'],name=plate['name'],bounds=placed['bounds'],dimensions=placed['dimensions'],sourcePauses=placed.get('sourcePauses',[])))
    if not any(p.get('role','normal_part')=='normal_part' for p in parts):raise ValueError('El proyecto no tiene piezas que guardar')
    mapping,paint=inherit_assignments(parts,form.get('mapping') if isinstance(form.get('mapping'),dict) else {},form.get('paintMapping'))
    colors=[c if isinstance(c,str) and re.fullmatch('#[0-9a-fA-F]{6}',c) else '#808080' for c in (form.get('colors') if isinstance(form.get('colors'),list) and form.get('colors') else data.get('colors') or ['#808080'])]
    printable=[p for p in parts if p.get('role','normal_part')=='normal_part']
    chosen={}
    for p in printable:
        v=mapping.get(p['id'],p.get('slot',1))
        chosen[p['id']]=v if type(v) is int and v>=1 else int(p.get('slot') or 1)
    for p in parts:
        if p.get('role','normal_part')!='normal_part':
            owner=next((q for q in printable if q.get('group')==p.get('group') and q.get('instanceKey')==p.get('instanceKey')),None) or next((q for q in printable if q.get('group')==p.get('group')),printable[0]);chosen[p['id']]=chosen[owner['id']]
    used=max([len(colors),*chosen.values()])
    colors=colors+['#808080']*(used-len(colors))
    filaments=list(form.get('filaments') or [])
    settings=None
    if machine_id and len(filaments)==len(colors):
        try:settings=engines.catalog.settings(printer.get('model',''),machine_id,form.get('process'),filaments,colors,data.get('settings'),form.get('keepDesign') is True,None,{},set(range(1,len(colors)+1)),machine_values)[0]
        except Exception:settings=None
    if settings is None:settings=dict(data.get('settings') or {},filament_colour=colors)
    settings['filament_colour']=colors
    full=dict(original,parts=parts,plates=out_plates,bounds=[[min(p['bounds'][0][i] for p in out_plates) for i in range(3)],[max(p['bounds'][1][i] for p in out_plates) for i in range(3)]],painted=any(face_properties.has_color(p) for p in printable),preservePlacement=True)
    full['dimensions']=[full['bounds'][1][i]-full['bounds'][0][i] for i in range(3)]
    ranges=anadidos.validate_ranges(form.get('heightRanges'))
    if ranges:full['heightRanges']=ranges
    paint_mapping=paint if isinstance(paint,dict) else ({} if full['painted'] else None)
    project_model.write_project(full,destination,settings,chosen,bed,paint_mapping=paint_mapping,workspace=True,save=True)
    # Posición exacta de cada objeto (centro XY y base, en la cama de su placa), en el orden en que se escribieron.
    anchors={}
    for p in parts:
        if p.get('role','normal_part')!='normal_part':continue
        k=p.get('instanceKey') or p.get('group','root');a=anchors.setdefault(k,[[float('inf')]*3,[float('-inf')]*3])
        for v in p['vertices']:
            for i in range(3):a[0][i]=min(a[0][i],v[i]);a[1][i]=max(a[1][i],v[i])
    order=list(dict.fromkeys(p.get('instanceKey') or p.get('group','root') for p in parts))
    return colors,[[round((anchors[k][0][0]+anchors[k][1][0])/2,6),round((anchors[k][0][1]+anchors[k][1][1])/2,6),round(anchors[k][0][2],6)] if k in anchors else None for k in order]

def save(engines,printer,payload):
    project=payload.get('project')
    data=engines.model(project)          # valida que el origen es un proyecto abierto desde «Abrir proyecto»
    source=Path(project).resolve()
    w=payload.get('workspace',{})
    clean=project_workspace.clean(w)
    name=clean_name(payload.get('name'),Path(source).stem+'_modificado')
    folder=engines.directory/'proyectos'/uuid.uuid4().hex;folder.mkdir(parents=True)
    destination=folder/name;baked=folder/'.escena_sin_estado.3mf'
    try:
        colors,anchors=bake(engines,printer,data,clean['form'],clean.get('plateDimensions'),baked)
        from object_layout import key as object_key
        keys=list(dict.fromkeys(object_key(p) for p in project_model.load(baked)['parts']))
        edits={k:dict(position=a,rotation=[0,0,0],scale=[1,1,1]) for k,a in zip(keys,anchors) if a}
        form={k:clean['form'][k] for k in SETTINGS_ONLY if k in clean['form']}
        form['colors']=colors;form['keepDesignChosen']=True
        if len(keys)==len(anchors):form['objectEdits']=edits
        state=dict(schema=2,model=printer.get('model'),origin=source.name,baked=True,workspace=dict(clean,form=form,plateDimensions={}))
        with zipfile.ZipFile(baked) as src,zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as dst:
            for info in src.infolist():
                with src.open(info) as fin,dst.open(zipfile.ZipInfo(info.filename,date_time=info.date_time),'w',force_zip64=True) as fout:shutil.copyfileobj(fin,fout,1<<20)
            if source.suffix.lower()=='.3mf':
                try:
                    with zipfile.ZipFile(source) as orig:
                        for info in orig.infolist():
                            if info.filename.startswith(AUX) and not info.is_dir():dst.writestr(info.filename,orig.read(info))
                except (OSError,zipfile.BadZipFile):pass
            dst.writestr(EMBEDDED,json.dumps(state,ensure_ascii=False))
        baked.unlink()
        from engines import inspect_project
        project_info=inspect_project(destination)
        result=engines.import_project(destination,project_info)
    except Exception:
        shutil.rmtree(folder,ignore_errors=True);raise
    return dict(result,saved=dict(name=name,path=str(destination),origin=source.name))

def embedded(engines,printer,project):
    """Estado guardado dentro del archivo por «Guardar como»; para otro modelo de impresora solo la disposición."""
    try:
        p=Path(project)
        if p.suffix.lower()!='.3mf' or not p.is_file():return None
        with zipfile.ZipFile(p) as z:
            if EMBEDDED not in z.namelist():return None
            value=json.loads(z.read(EMBEDDED))
    except (OSError,ValueError,zipfile.BadZipFile):return None
    w=value.get('workspace') if isinstance(value,dict) else None
    if not isinstance(w,dict) or not isinstance(w.get('form'),dict):return None
    w=project_workspace.clean(w)
    if value.get('model')!=printer.get('model'):
        w=dict(w,form={k:v for k,v in w['form'].items() if k in GEOMETRY})
    return w
