"""044: «Importar». Añade las piezas de otro archivo (3MF, STL u OBJ) al proyecto abierto, en la placa actual o en
placas nuevas, sin cerrar el proyecto. Ningún archivo original se modifica: el resultado es un 3MF nuevo (como
«Guardar como») que conserva todo el estado de edición del proyecto abierto y se abre en su lugar.

Cómo se hace, sin reescribir el 3MF del proyecto:
- Se copia el 3MF del proyecto entrada por entrada. En su modelo principal se añaden, al final, los objetos importados
  (malla + objeto contenedor, la misma estructura que usan Bambu/Orca) y sus elementos de <build>. Al ir al final, las
  piezas y objetos que ya existían conservan sus identificadores, y con ellos todos los cambios guardados.
- Los objetos nuevos entran en la placa del archivo (model_settings.config) y, si van a otra placa (nueva o añadida por
  el usuario), se mueven con «extraPlates»/«objectPlates», el mismo mecanismo que usa el editor.
- La pieza importada conserva su forma, sus partes (negativos, modificadores) y su pintura por cara.
"""
import json,re,uuid,zipfile,shutil,posixpath,tempfile
from pathlib import Path
from xml.sax.saxutils import quoteattr
import project_model,project_workspace,face_properties,guardar_como

def _key(p):return str(p.get('instanceKey') or p.get('group','root') or p['id'])

def _root_name(z):
    root='3D/3dmodel.model'
    if '_rels/.rels' in z.namelist():
        rel=project_model.xml(z.read('_rels/.rels'))
        root=next((e.get('Target').lstrip('/') for e in rel if e.get('Type','').endswith('/3dmodel')),root)
    return posixpath.normpath(root)

def _imported_groups(data):
    """Objetos del archivo importado, agrupados por objeto/instancia y por placa."""
    groups={}
    for p in data['parts']:
        if not p['triangles']:continue
        groups.setdefault(_key(p),[]).append(p)
    return groups

def _objects_xml(groups,first_id,slot_limit):
    """Malla por parte + objeto contenedor por grupo. Devuelve (xml, [(wrapper_id, rows, plate)])."""
    out=[];wrappers=[];next_id=first_id
    for key,rows in groups.items():
        mesh_ids=[]
        for p in rows:
            oid=next_id;next_id+=1;mesh_ids.append(oid)
            out.append('<object id="'+str(oid)+'" type="model"><mesh><vertices>')
            out.extend('<vertex x="'+format(v[0],'.9g')+'" y="'+format(v[1],'.9g')+'" z="'+format(v[2],'.9g')+'"/>' for v in p['vertices'])
            out.append('</vertices><triangles>')
            attrs=p.get('triangle_attributes',{})
            for j,t in enumerate(p['triangles']):
                extra=attrs.get(j,{}) if isinstance(attrs,dict) else attrs[j] if attrs else {}
                if p.get('role','normal_part')!='normal_part':extra={k:v for k,v in extra.items() if k!='paint_color'}
                out.append('<triangle v1="'+str(t[0])+'" v2="'+str(t[1])+'" v3="'+str(t[2])+'"'+face_properties.serialize(extra)+'/>')
            out.append('</triangles></mesh></object>')
        wid=next_id;next_id+=1
        out.append('<object id="'+str(wid)+'" type="model"><components>'+''.join('<component objectid="'+str(m)+'"/>' for m in mesh_ids)+'</components></object>')
        wrappers.append((wid,list(zip(mesh_ids,rows)),rows[0].get('plate','1')))
    return ''.join(out),wrappers

def _settings_xml(wrappers,slot_limit):
    out=[]
    for wid,rows,_ in wrappers:
        owner=next((p for _,p in rows if p.get('role','normal_part')=='normal_part'),rows[0][1])
        def slot(p):return str(p['slot'] if 1<=int(p.get('slot',1))<=slot_limit else 1)
        out.append('<object id="'+str(wid)+'"><metadata key="name" value='+quoteattr(str(owner.get('name') or 'Pieza'))+'/><metadata key="extruder" value="'+slot(owner)+'"/>')
        for mid,p in rows:
            role=p.get('role','normal_part')
            out.append('<part id="'+str(mid)+'" subtype="'+role+'"><metadata key="name" value='+quoteattr(str(p.get('name') or 'Pieza'))+'/><metadata key="extruder" value="'+(slot(p) if role=='normal_part' else '0')+'"/></part>')
        out.append('</object>')
    return ''.join(out)

def _insert_before_last(text,marker,addition):
    i=text.rfind(marker)
    if i<0:raise ValueError('Este proyecto no admite importar piezas (estructura 3MF no reconocida)')
    return text[:i]+addition+text[i:]

def merge(engines,printer,payload):
    project=payload.get('project');incoming=payload.get('imported')
    base_data=engines.model(project)                 # ambos deben venir de «Abrir proyecto» (carpeta de proyectos)
    other=engines.model(incoming)
    if Path(project).resolve()==Path(incoming).resolve():raise ValueError('Elige otro archivo para importar')
    target=payload.get('target','current')
    if target not in ('current','new'):raise ValueError('Destino de importación no válido')
    state=project_workspace.clean(payload.get('workspace',{}))
    form=dict(state['form'])
    base_path=Path(project).resolve()
    folder=engines.directory/'proyectos'/uuid.uuid4().hex;folder.mkdir(parents=True)
    name=guardar_como.clean_name(payload.get('name') or (base_path.stem+' + '+Path(incoming).stem),base_path.stem+'_importado')
    destination=folder/name
    try:
        # 1) Base en 3MF (STL/OBJ → 3MF mínimo con las mismas piezas; se traducen las claves de objeto).
        if base_path.suffix.lower()!='.3mf':
            temp=folder/'base.3mf';mapping=guardar_como._write_minimal_3mf(base_data,temp)
            form=guardar_como.remap_keys(form,mapping);base_zip=temp
        else:base_zip=base_path
        groups=_imported_groups(other)
        if not groups:raise ValueError('El archivo importado no tiene piezas imprimibles')
        with zipfile.ZipFile(base_zip) as z:
            root=_root_name(z);main=z.read(root).decode('utf8')
            ids=[int(v) for v in re.findall(r'<(?:\w+:)?object\b[^>]*?\bid="(\d+)"',main)]
            first=max(ids or [0])+1
            colors=form.get('colors') if isinstance(form.get('colors'),list) else base_data['colors']
            slot_limit=max(1,len(colors or [1]))
            # Posición: a la derecha de lo que ya hay en la placa (10 mm de separación), apoyada en la cama.
            plate_now=str(state.get('plate') or '1')
            file_plates=[p['id'] for p in base_data['plates'] if p['id']!='unassigned']
            file_plate=plate_now if plate_now in file_plates else (file_plates[0] if file_plates else '1')
            ref=next((p for p in base_data['plates'] if p['id']==file_plate),base_data['plates'][0])
            objects,wrappers=_objects_xml(groups,first,slot_limit)
            by_plate={}
            for wid,rows,plate in wrappers:by_plate.setdefault(plate,[]).append((wid,rows))
            extra=list(form.get('extraPlates') or []);moves=dict(form.get('objectPlates') or {})
            used=max([0]+[int(x['id'][1:]) for x in extra if isinstance(x,dict) and re.fullmatch(r'n\d{1,3}',str(x.get('id','')))])
            total_plates=len(file_plates)+len(extra)
            items=[];new_plates=[]
            for index,(plate,members) in enumerate(by_plate.items()):
                parts=[p for _,rows in members for _,p in rows if p.get('role','normal_part')=='normal_part'] or [p for _,rows in members for _,p in rows]
                lo=[min(p['bounds'][0][k] for p in parts) for k in range(3)];hi=[max(p['bounds'][1][k] for p in parts) for k in range(3)]
                rlo,rhi=ref['bounds']
                if target=='current':
                    dx=(rhi[0]+10-lo[0]) if ref.get('printableParts') else (rlo[0]-lo[0]);dy=rlo[1]-lo[1]
                    destination_plate=plate_now
                else:
                    dx=rlo[0]-lo[0];dy=rlo[1]-lo[1];used+=1;total_plates+=1
                    destination_plate='n'+str(used);extra.append(dict(id=destination_plate,name='Placa '+str(total_plates)));new_plates.append(destination_plate)
                for wid,_ in members:
                    items.append('<item objectid="'+str(wid)+'" transform="1 0 0 0 1 0 0 0 1 '+format(dx,'.9g')+' '+format(dy,'.9g')+' '+format(-lo[2],'.9g')+'" printable="1"/>')
                    if destination_plate!=file_plate:moves[str(wid)+':0']=destination_plate
            main=_insert_before_last(main,'</resources>',objects)
            main=_insert_before_last(main,'</build>',''.join(items))
            settings_text=z.read('Metadata/model_settings.config').decode('utf8') if 'Metadata/model_settings.config' in z.namelist() else None
            if settings_text is not None:
                settings_text=_insert_before_last(settings_text,'</config>',_settings_xml(wrappers,slot_limit))
                # Las instancias nuevas, en la placa del archivo (si no, el cargador crearía «Fuera de las placas»).
                if '<plate>' in settings_text:
                    instances=''.join('<model_instance><metadata key="object_id" value="'+str(wid)+'"/><metadata key="instance_id" value="0"/></model_instance>' for wid,_,_ in wrappers)
                    done=False
                    for m in re.finditer(r'<plate>(.*?)</plate>',settings_text,flags=re.S):
                        if re.search(r'key="plater_id"\s+value="'+re.escape(file_plate)+'"',m.group(1)):
                            settings_text=settings_text[:m.end()-len('</plate>')]+instances+settings_text[m.end()-len('</plate>'):];done=True;break
                    if not done:
                        m=re.search(r'</plate>',settings_text);settings_text=settings_text[:m.start()]+instances+settings_text[m.start():]
            if extra:form['extraPlates']=extra
            if moves:form['objectPlates']=moves
            embedded=dict(schema=1,model=printer.get('model'),origin=base_path.name,imported=Path(incoming).name,workspace=dict(state,form=form,plate=new_plates[0] if new_plates else state.get('plate','1')))
            with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as dst:
                for info in z.infolist():
                    if info.filename in (root,'Metadata/model_settings.config',guardar_como.EMBEDDED):continue
                    with z.open(info) as fin,dst.open(zipfile.ZipInfo(info.filename,date_time=info.date_time),'w',force_zip64=True) as fout:shutil.copyfileobj(fin,fout,1<<20)
                dst.writestr(root,main)
                if settings_text is not None:dst.writestr('Metadata/model_settings.config',settings_text)
                dst.writestr(guardar_como.EMBEDDED,json.dumps(embedded,ensure_ascii=False))
        (folder/'base.3mf').unlink(missing_ok=True)
        from engines import inspect_project
        result=engines.import_project(destination,inspect_project(destination))
    except Exception:
        shutil.rmtree(folder,ignore_errors=True);raise
    plate_ids=new_plates if target=='new' else [plate_now]
    return dict(result,merged=dict(name=name,path=str(destination),origin=base_path.name,imported=Path(incoming).name,objects=len(wrappers),target=target,plates=plate_ids))
