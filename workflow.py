# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Integrated geometry -> target profiles -> real Orca process -> artifacts."""
import hashlib,json,math,os,re,shutil,struct,subprocess,threading,time,uuid,zipfile
from pathlib import Path
from engines import Engines, existing_path
from profile_catalog import Catalog,canonical
import project_model,machine_settings,corte
ROOT=Path(__file__).resolve().parent

def machine_bed(machine):
    points=[list(map(float,v.split('x'))) for v in machine.get('printable_area',['0x0','220x220'])]
    return [max(p[i] for p in points)-min(p[i] for p in points) for i in (0,1)]+[float(machine.get('printable_height','220'))],points

class Workflow(Engines):
    def __init__(self,directory,auto_detect=True):
        super().__init__(directory,auto_detect=False)
        from preview_store import PreviewStore
        self.preview_store=PreviewStore(self)
        self.catalog=Catalog(custom_directory=self.directory);self.machine_store=machine_settings.Store(self.directory/'ajustes_impresora.json');self._migrate_bindings();self.prepared={};self.model_cache={};self.operations={};self.preparing={};self.scene_lock=threading.RLock();self.load_lock=threading.RLock()
        folder=self.directory/'laminados'
        for p in folder.glob('*/resultado.json'):
            try:
                job=json.loads(p.read_text(encoding='utf8'))
                if job.get('status')=='running':job.update(status='failed',message='El programa se cerró antes de terminar el laminado')
                if job.get('transfer',{}).get('status') in ('sending','verifying'):job['transfer']=dict(status='uncertain',message='La aplicación se cerró durante el envío. Comprueba el archivo en la impresora antes de repetirlo.')
                if job.get('status')=='completed' and 'stats' not in job and job.get('gcode'):
                    from gcode_stats import read as gcode_stats
                    try:job['stats']=gcode_stats(job['gcode'])
                    except OSError:job['stats']={}
                # 033: los laminados reutilizados se guardaron sin la ruta del 3MF y Flashforge/Bambu no podían enviarlos.
                if job.get('status')=='completed' and not job.get('output') and (p.parent/'resultado.3mf').is_file():job['output']=str(p.parent/'resultado.3mf')
                self.jobs[job['id']]=job
            except (OSError,ValueError,KeyError):pass
        if auto_detect:self.detect()
    def snapshot(self):
        with self.lock:
            result=super().snapshot();result['jobs']=json.loads(json.dumps(result['jobs']));return result

    def detect(self):
        super().detect()
        bundled=ROOT/'motor'/'orca-slicer.exe'
        alternate=os.environ.get('IMAQUINA_ORCA_EXECUTABLE')
        if alternate:bundled=Path(alternate)
        if bundled.is_file():
            with self.lock:self.config['executables']['orca']=str(bundled.resolve());self.persist()
    def model(self,path,progress=None):
        p=existing_path(path,{'.stl','.obj','.3mf'})
        if not p.is_relative_to(self.directory/'proyectos'):raise ValueError('Abre el archivo desde Abrir proyecto')
        stamp=(str(p),p.stat().st_mtime_ns,p.stat().st_size)
        with self.lock:
            cached=self.model_cache.get(stamp)
        if cached:return cached
        with self.load_lock:
            with self.lock:cached=self.model_cache.get(stamp)
            if cached:return cached
            with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            with self.lock:reused=next((v for v in self.model_cache.values() if v.get('sourceSha256')==digest),None)
            if reused is not None:
                with self.lock:self.model_cache={stamp:reused}
                return reused
            data=project_model.load(p,progress=progress);data['sourceSha256']=digest
            with self.lock:
                if len(self.model_cache)>2:self.model_cache.clear()
                self.model_cache[stamp]=data
            return data
    def geometry(self,path):return dict(ok=True,**project_model.summary(self.model(path),meshes=False))
    def _migrate_bindings(self):
        # 033: los perfiles elegidos con el catálogo anterior pasan a su equivalente oficial.
        for b in self.config.get('bindings',{}).values():
            for key in ('machine','process'):
                if b.get(key):b[key]=self.catalog.current_id(b[key])
            if isinstance(b.get('filaments'),list):b['filaments']=[self.catalog.current_id(v) for v in b['filaments']]
    def options(self,model,machine=None,printer=None,lang='es'):
        result=dict(ok=True,**self.catalog.options(model,machine));selected=result.get('machine')
        if selected:
            from settings_editor import PLATE_NAMES
            from official_names import name
            result['bedNames']={k:name(t,self.catalog.items[selected['id']]['vendor'],lang) for k,t in PLATE_NAMES.items()}
        if printer and selected:
            values=self.machine_values(printer,selected['id'])
            if values:
                value=machine_settings.apply(self.catalog.item(selected['id'],'machine'),values);bed,points=machine_bed(value)
                result['machine']=dict(selected,bed=bed,bedPolygon=points,changed=len(values))
        return result
    def layout_settings(self,model,machine,process,project=None,keep=False,printer=None,lang='es',once=''):
        data=self.model(project) if project else None;source=data['settings'] if data else None
        # 044: los ajustes «solo para esta impresión» (p. ej. la torre de purga en Multimaterial) también se ven en el editor.
        try:once=json.loads(once) if once else None
        except ValueError:once=None
        result=dict(ok=True,**self.catalog.layout(model,machine,process,source,keep,self.machine_values(printer,machine) if printer else None,once if isinstance(once,dict) else None))
        result['fileDifferences']=self.catalog.file_differences(process,source or {},lang)
        result['fileParts']=sum(bool(p.get('settings')) and p.get('role','normal_part')=='normal_part' for p in data['parts']) if data else 0
        return result
    # 035: ajustes de la impresora (por impresora registrada y perfil de máquina).
    def machine_values(self,printer,machine_id,once=None):
        machine=self.catalog.item(machine_id,'machine');values=self.machine_store.get(printer,machine['name'],machine)
        if isinstance(once,dict) and once:values=machine_settings.clean(machine,{**values,**once})
        return values
    def machine_editor(self,printer,payload,lang='es'):
        machine_id=self.catalog.current_id(payload.get('machine'));action=payload.get('action','view')
        if machine_id not in {m['id'] for m in self.catalog.options(printer.get('model',''),machine_id)['machines']}:raise ValueError('El perfil de máquina no corresponde a la impresora seleccionada')
        machine=self.catalog.item(machine_id,'machine');values=payload.get('values') or {}
        if not isinstance(values,dict):raise ValueError('Los ajustes deben ser un objeto')
        if action=='save':return dict(ok=True,values=self.machine_store.save(printer['id'],machine['name'],machine,values))
        saved=self.machine_store.get(printer['id'],machine['name'],machine)
        if action=='once':
            bed,points=machine_bed(machine_settings.apply(machine,machine_settings.clean(machine,{**saved,**values})))
            return dict(ok=True,bed=bed,bedPolygon=points,values=machine_settings.checked(machine,values))
        shown=machine_settings.clean(machine,values if payload.get('replace') else {**saved,**values})
        return dict(ok=True,machine=machine['name'],saved=saved,pages=machine_settings.pages(machine,shown,self.catalog.items[machine_id]['vendor'],lang))
    def prepare(self,printer,payload,progress=None):
        workspace=payload.get('scope')=='workspace';keep=payload.get('keepDesign') is True
        machine_id=self.catalog.current_id(payload.get('machine'))
        once=payload.get('onceSettings');once=once if isinstance(once,dict) else {}
        machine_values=self.machine_values(printer['id'],machine_id,once.get('machine'))
        machine=machine_settings.apply(self.catalog.item(machine_id,'machine'),machine_values)
        import anadidos  # 058: partes añadidas desde el clic derecho (pieza, negativa, modificador, soportes)
        original=project_model.assign_plates(anadidos.add_parts(corte.cut_objects(project_model.clone_objects(project_model.split_shells(self.model(payload.get('project')),payload.get('shellSplits')),payload.get('objectClones')),payload.get('objectCuts')),payload.get('addedParts'),load=self.model),payload.get('extraPlates'),payload.get('objectPlates'))  # 048: cortes
        ranges=anadidos.validate_ranges(payload.get('heightRanges'))  # 058: modificador de rango de altura
        data=project_model.resize_workspace(original,payload.get('plateDimensions')) if workspace else project_model.resized(project_model.select_plate(original,payload.get('plate')),payload.get('dimensions'))
        if not workspace:
            from object_layout import place,key,validate_copies,COPY_SEPARATOR
            bed_size=machine_bed(machine)[0]
            edits=payload.get('objectEdits',{})
            if not isinstance(edits,dict):raise ValueError('Transformaciones no válidas')
            selected_keys={key(p) for p in data['parts']};all_keys={key(p) for p in original['parts']}
            # Copias (instancias duplicadas): se validan contra todo el proyecto y se aplican solo las de esta placa.
            copies=payload.get('objectCopies') or []
            copy_keys=set(validate_copies(copies,all_keys))
            if set(edits)-all_keys-copy_keys:raise ValueError('El objeto editado no pertenece al proyecto')
            plate_copies=[c for c in copies if c['source'] in selected_keys]
            plate_copy_keys={c['source']+COPY_SEPARATOR+c['id'] for c in plate_copies}
            from object_layout import part_offsets
            offsets=part_offsets(payload.get('partOffsets'),{p['id'] for p in original['parts']})
            data=place(data,bed_size,{k:v for k,v in edits.items() if k in selected_keys or k in plate_copy_keys},plate_copies,offsets)
        # 035: manda el perfil oficial; los ajustes propios de cada pieza del archivo solo si el usuario conserva el diseño.
        if not keep:data=dict(data,parts=[dict(p,settings={}) if p.get('settings') and p.get('role','normal_part')=='normal_part' else p for p in data['parts']])
        if ranges:data=dict(data,heightRanges=ranges)
        parts=data['parts']
        from object_layout import inherit_assignments
        mapping,inherited_paint=inherit_assignments(parts,payload.get('mapping',{}),payload.get('paintMapping'))
        if payload.get('paintMapping') is not None:payload=dict(payload,paintMapping=inherited_paint)
        # Single-nozzle multi-material machines retain independent filament slots.
        count=max(1,int(printer.get('slotCount') or len(machine.get('nozzle_diameter',[])) or 1))
        # 063: accesorios (MultiACE+ suma las ranuras de los ACE como slots; la tapa fija el modo de la cámara).
        import accesorios
        acc=accesorios.effective(self.directory,printer,payload.get('accessoriesOnce'));count=accesorios.slots(printer,acc,count)
        if not 1<=count<=32:raise ValueError('Número de slots de la impresora no válido')
        printable=[p for p in parts if p.get('role','normal_part')=='normal_part']
        if not printable:raise ValueError('El proyecto no contiene piezas imprimibles')
        # 057: mezclas de colores (filamentos virtuales count+1…); solo las usadas por alguna pieza van al motor.
        import mezclas
        mixes=mezclas.validate(payload.get('mixes') or [],count) if payload.get('mixes') else []
        chosen={}
        for p in printable:
            value=mapping.get(p['id'],p['slot'])
            if type(value) is not int or not 1<=value<=count+len(mixes):raise ValueError('Asigna '+p['name']+' (placa '+p.get('plate','1')+') a un slot disponible en la impresora de destino')
            chosen[p['id']]=value
        for p in parts:
            if p.get('role','normal_part')!='normal_part':
                owner=next((q for q in printable if q.get('group')==p.get('group')),printable[0]);chosen[p['id']]=chosen[owner['id']]
        if payload.get('reviewed') is not True:raise ValueError('Revisa los materiales y la asignación de slots antes de preparar')
        colors=payload.get('colors',data['colors'])
        # 065: pintado por región (una zona concreta de una pieza, p. ej. la nariz). Sus slots destino se validan y se
        # cuentan como activos igual que los de las zonas; las caras exactas las aplica project_model.write_project.
        region_slots=[]
        printable_ids={p['id'] for p in printable}
        for part_id,regs in (payload.get('paintRegions') or {}).items():
            if part_id not in printable_ids or not isinstance(regs,list):continue
            for r in regs:
                s=r.get('slot') if isinstance(r,dict) else None
                if not s:continue
                if type(s) is not int or not 1<=s<=count:raise ValueError('Una zona pintada de '+str(part_id)+' usa un slot no disponible')
                region_slots.append(s)
        paint_mapping=payload.get('paintMapping')
        if paint_mapping is not None:
            if not isinstance(paint_mapping,dict):raise ValueError('Asignación de zonas de color no válida')
            values=[]
            for p in printable:
                zones=paint_mapping.get(p['id'],{})
                if not isinstance(zones,dict):raise ValueError('Asignación de zonas de color no válida')
                for zone in p.get('paintZones',[]):
                    value=zones.get(str(zone['slot']),zone['slot'])
                    # 073: una zona pintada puede usar una mezcla (slot count+1…count+len(mixes)), igual que el cuerpo. El slot
                    # de la mezcla es un índice de filamento válido en el proyecto (Snapmaker lo entiende por mixed_filament_definitions)
                    # y la pintura por cara admite índices 0-32 (paint_mapping). El accounting físico usa sus componentes.
                    if type(value) is not int or not 1<=value<=count+len(mixes):raise ValueError('Asigna el color de origen T'+str(zone['slot'])+' de '+p['name']+' (placa '+p.get('plate','1')+') a un slot disponible')
                    values.append(value)
            used=max([1,*(i for v in chosen.values() for i in mezclas.components(v,count,mixes)),*(i for v in values for i in mezclas.components(v,count,mixes)),*region_slots])
        else:used=max(max(i for v in chosen.values() for i in mezclas.components(v,count,mixes)),len(data['colors']) if data['painted'] else 1,*region_slots or [1])
        # 064: modo Cabezal de MultiACE+: el cabezal que alimenta un ACE se descarga; su propio slot no se puede usar.
        blocked=accesorios.fed(printer,acc,count-accesorios.slots(printer,acc,0))
        if blocked:
            taken={i for v in chosen.values() for i in mezclas.components(v,count,mixes)}|({i for v in values for i in mezclas.components(v,count,mixes)} if paint_mapping is not None else set())
            for h,ace in sorted(blocked.items()):
                if h in taken:raise ValueError('T%d no se puede usar: el cabezal %d trabaja solo con las ranuras del ACE %d (modo Cabezal de MultiACE+). Asigna esas piezas a otro slot'%(h,h,ace))
        mixed_used=sorted({chosen[p['id']] for p in printable if chosen[p['id']]>count}|({v for v in values if v>count} if paint_mapping is not None else set()))  # 073: la mezcla cuenta aunque se use solo en una zona
        if mixed_used and str(machine.get('single_extruder_multi_material','0'))=='1' and payload.get('allowPurgeMixes') is not True:raise ValueError('Esta impresora purga en cada cambio de color: activa «Usar mezclas aunque gaste más» o asigna slots normales')
        filaments=payload.get('filaments',[])
        active_slots={i for p in printable for i in mezclas.components(chosen[p['id']],count,mixes)}
        active_slots.update(region_slots)
        if paint_mapping is not None:active_slots.update(i for v in values for i in mezclas.components(v,count,mixes))  # 073: una zona con mezcla activa sus componentes físicos
        elif data['painted']:active_slots.update(range(1,len(data['colors'])+1))
        if len(filaments)!=used or len(colors)!=used or any(not re.fullmatch('#[a-fA-F0-9]{6}',str(c)) and i+1 in active_slots for i,c in enumerate(colors)):raise ValueError('Selecciona perfil y color para cada slot utilizado')
        # Orca requires a color for every array entry, even an unused gap. This neutral
        # serialization value never represents a physical spool in the interface.
        colors=[c if re.fullmatch('#[a-fA-F0-9]{6}',str(c)) else '#808080' for c in colors]
        palette=getattr(self,'palettes',{}).get(printer['id'],{})
        if palette.get('available') and 0<=time.time()*1000-palette.get('timestamp',0)<15000:
            physical={s['slot']:s for s in palette.get('slots',[])}
            # Slots elegidos por el usuario en Colores por pieza (color/spool distinto de la lectura): se permiten y se
            # informan en el reporte para avisar antes de enviar que hay que cargar ese filamento.
            planned={int(v) for v in payload.get('plannedSlots') or [] if type(v) is int}
            for slot in active_slots:
                if slot in planned:continue
                row=physical.get(slot,{})
                if row.get('selectable') is False or row.get('present') is False or not row.get('color'):raise ValueError('T'+str(slot)+' no tiene filamento físico disponible. Elige un slot cargado.')
        settings,bed,report=self.catalog.settings(printer.get('model',''),machine_id,payload.get('process'),filaments,colors,data['settings'],keep,payload.get('bedType'),once,active_slots,machine_values,cover=accesorios.cover_mode(acc))
        if mixed_used:settings.update(mezclas.settings_for(mixes,data.get('settings') or {},payload.get('mixGradientMode')));report.update(mixes=len(mixed_used),bedSize=list(machine_bed(machine)[0][:2]))
        if machine_values:report['machineChanges']=sorted(machine_values)
        report.update(plannedSlots=sorted(int(v) for v in set(payload.get('plannedSlots') or []) if type(v) is int and v in active_slots),activeSlots=sorted(active_slots),headCount=len(machine.get('nozzle_diameter',[])),singleExtruderMultiMaterial=str(machine.get('single_extruder_multi_material','0'))=='1',materialTypes=[(self.catalog.item(fid,'filament').get('filament_type') or ['PLA'])[0] for fid in filaments])
        from profile_catalog import canonical
        if canonical(printer.get('model')) in ('flashforgecreator5pro','flashforgecreator5') and printer.get('protocol')=='moonraker':
            open_creator=dict(machine_start_gcode='; Imaquina - OpenCreator\nSET_PRINT_STATS_INFO TOTAL_LAYER=[total_layer_count]\nM140 S[bed_temperature_initial_layer_single]\nM191 S[overall_chamber_temperature]\nM106\nM106 P2 S0\nM106 S0\nM106 P3 S0\nG90\nM83',machine_end_gcode='; OpenCreator handles print end',machine_pause_gcode='PAUSE',layer_change_gcode='SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}',before_layer_change_gcode='',template_custom_gcode='',file_header_gcode='')
            settings.update({k:v for k,v in open_creator.items() if k not in machine_values})
        from tower_layout import position as position_tower
        report['towerPlacement']=position_tower(data,settings,bed,payload.get('towerPos'),len(active_slots)) if not workspace else None
        # Capas esperadas (solo para el porcentaje durante la exportación del G-code; Orca decide las reales).
        try:
            def first(v):return float(str(v[0] if isinstance(v,list) else v).rstrip('%'))
            height=float(payload.get('estimatedHeight') or data.get('dimensions',[0,0,0])[2] or 0);lh=first(settings.get('layer_height','0.2'));fl=first(settings.get('initial_layer_print_height',lh))
            report['estimatedLayers']=max(1,int(math.ceil(max(0.0,height-fl)/lh))+1) if height>0 and lh>0 else 0
        except (TypeError,ValueError,IndexError):report['estimatedLayers']=0
        # Firma opaca de la disposición enviada por el editor; el panel solo permite enviar laminados con la firma vigente.
        signature=payload.get('layoutSignature');report['layoutSignature']=signature[:96] if isinstance(signature,str) and signature else 'sin-cambios'
        # 062: con qué ajustes se laminó (perfil, colores, parámetros de máquina): si cambian, el laminado deja de valer.
        chosen_settings=payload.get('settingsSignature');report['settingsSignature']=chosen_settings[:64] if isinstance(chosen_settings,str) and chosen_settings else None
        uid=uuid.uuid4().hex;folder=self.directory/'preparados'/uid;folder.mkdir(parents=True)
        output=folder/'proyecto_destino.3mf'
        try:project_model.write_project(data,output,settings,chosen,bed,progress=progress,paint_mapping=paint_mapping,workspace=workspace,paint_regions=payload.get('paintRegions'))
        except Exception:shutil.rmtree(folder);raise
        report.update(objectEdits=payload.get('objectEdits',{}),scope='workspace' if workspace else 'plate',plates=[dict(id=p['id'],name=p['name']) for p in data.get('plates',[])],plate=data.get('selectedPlate'),plateName=data.get('plateName'),sourcePauses=[max(0,z-(0 if data.get('preservePlacement') else data['bounds'][0][2])) for z in data.get('sourcePauses',[])],auxiliaries=[dict(id=p['id'],role=p.get('role'),slot=None) for p in parts if p.get('role','normal_part')!='normal_part'],pauseCommand=settings.get('machine_pause_gcode',''),source=data['sourceModel'],target=printer.get('model',''),sourceSha256=hashlib.sha256(Path(payload['project']).read_bytes()).hexdigest(),colors=colors,mapping=chosen,paintMapping=paint_mapping,dimensions=data['dimensions'],bed=bed,bedOrigin=project_model.bed_origin(settings),
                      note='Se sustituyó la configuración de máquina; se conserva la geometría y la asignación elegida. El G-code anterior no se reutiliza.')
        result=dict(id=uid,printer=printer['id'],model=printer.get('model',''),project=payload['project'],path=str(output),report=report,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),accessories=acc)
        (folder/'preparacion.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
        with self.lock:
            self.prepared[uid]=result
            self.config['bindings'][printer['id']]=dict(engine='orca',machine=machine_id,process=payload['process'],filaments=filaments,colors=colors,model=printer.get('model',''),reviewed=True,profiles={})
            self.persist()
        return dict(ok=True,prepared=result)
    def prepared_file(self,uid,pid):
        with self.lock:item=self.prepared.get(uid)
        if not item or item['printer']!=pid:raise ValueError('Prepara el proyecto para esta impresora')
        p=existing_path(item['path'],{'.3mf'})
        if hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('El proyecto preparado cambió; vuelve a prepararlo')
        return item
    def slice_prepared(self,printer,uid):
        pid=printer['id']
        with self.lock:
            item=self.prepared.get(uid)
            if not item or item['printer']!=pid:raise ValueError('Prepara el proyecto para esta impresora')
            if item['report'].get('scope')=='workspace':raise ValueError('Selecciona una placa para laminar desde el panel; el editor contiene todas las placas')
            if item['model']!=printer.get('model',''):raise ValueError('El modelo de la impresora cambió; prepara de nuevo')
            if pid in self.running:raise ValueError('Esta impresora ya está laminando')
            jobid=uuid.uuid4().hex;folder=self.directory/'laminados'/jobid;folder.mkdir(parents=True)
            self.jobs[jobid]=dict(schemaVersion=17,id=jobid,printer=pid,model=printer.get('model',''),name=Path(item['project']).name,project=item['project'],sourceSha256=item['report']['sourceSha256'],status='running',progress=0,created=int(time.time()*1000),output='',message='Laminando · preparando el proyecto',inputSha256=item['sha256'],report=item['report'])
            self.running[pid]=jobid
        # 062: copiar y firmar el proyecto (y, si se reutiliza, el G-code de decenas de MB) se hace fuera del candado; antes
        # todas las demás peticiones esperaban detrás y aparecía «El servicio tardó demasiado».
        try:
            item=self.prepared_file(uid,pid)
            input_file=folder/'entrada.3mf';shutil.copyfile(item['path'],input_file)
            output=folder/'resultado.3mf'
            engine=self.engine_for(item)
            if engine=='snapmaker':input_file=self._mixed_input(input_file,item)
            args=[str(self.executable(engine)),'--datadir',str(folder/'motor-config'),'--outputdir',str(folder),'--debug','4','--slice','1','--mtcpp',str(max(1000000,sum(len(p['triangles']) for p in self.model(item['project'])['parts']))),'--mstpp','1800','--export-3mf',output.name,str(input_file)]
            thumbs=printer.get('protocol') not in ('bambu','flashforge')
            import accesorios
            acc=item.get('accessories') or accesorios.get(self.directory,printer)  # 064: los de la preparación (puede ser «solo esta impresión»)
            key=self._content_key(input_file,printer,thumbs,engine,accesorios.signature(acc))
            with self.lock:
                job=self.jobs[jobid];job.update(engine=engine,contentKey=key,accessories=acc,message='Laminando · iniciando el motor')
                # 029: si ya se laminó exactamente el mismo proyecto preparado (mismo contenido, mismo motor, misma impresora),
                # se reutiliza ese resultado: es idéntico byte a byte y no hace falta volver a esperar al motor.
                if engine=='snapmaker':job['partsBox']=getattr(self,'_mixed_box',None)
            if self._reuse_slice(jobid,folder,key):
                with self.lock:self.running.pop(pid,None)
                return dict(ok=True,id=jobid,reused=True)
            with self.lock:(folder/'resultado.json').write_text(json.dumps(self.jobs[jobid],ensure_ascii=False),encoding='utf8')
        except BaseException:
            with self.lock:self.running.pop(pid,None);self.jobs.pop(jobid,None)
            raise
        threading.Thread(target=self._run_integrated,args=(jobid,pid,args,folder,output,thumbs),daemon=True).start()
        return dict(ok=True,id=jobid)
    def engine_for(self,item):
        """057: las mezclas de colores solo las lamina el programa oficial de Snapmaker (Snapmaker Orca)."""
        if not item['report'].get('mixes'):return 'orca'
        try:self.executable('snapmaker')
        except ValueError:raise ValueError('Falta Snapmaker Orca. Este proyecto usa mezclas de colores y solo el programa oficial de Snapmaker sabe laminarlas: instálalo y vuelve a pulsar «Laminar» (no hace falta abrirlo).')
        return 'snapmaker'
    def _content_key(self,path,printer,thumbs,engine='orca',accessories=None):
        h=hashlib.sha256()
        with zipfile.ZipFile(path) as z:
            for info in sorted(z.infolist(),key=lambda i:i.filename):
                h.update(info.filename.encode('utf8')+b'\0');h.update(hashlib.sha256(z.read(info)).digest())
        exe=Path(self.executable(engine));st=exe.stat()
        h.update(json.dumps([str(exe),st.st_size,st.st_mtime_ns,printer.get('model',''),bool(thumbs),19]+([accessories] if accessories else [])).encode())
        return h.hexdigest()
    def _reuse_slice(self,jobid,folder,key):
        with self.lock:candidates=sorted(list(self.jobs.values()),key=lambda j:j.get('created',0),reverse=True)
        for old in candidates:
            if old.get('id')==jobid or old.get('contentKey')!=key or old.get('status')!='completed':continue
            src=self.directory/'laminados'/old['id']
            try:
                out,gc=src/'resultado.3mf',src/'resultado.gcode'
                if hashlib.sha256(out.read_bytes()).hexdigest()!=old.get('outputSha256') or hashlib.sha256(gc.read_bytes()).hexdigest()!=old.get('gcodeSha256'):continue
                shutil.copyfile(out,folder/'resultado.3mf');shutil.copyfile(gc,folder/'resultado.gcode')
            except OSError:continue
            with self.lock:
             job=self.jobs[jobid]
             st=dict(old.get('stats') or {})
             if 'towerG' not in st:  # 064: los reutilizados de antes no traían la torre de purga
                 import gcode_stats as _gs
                 try:st.update(_gs.tower(folder/'resultado.gcode',st))
                 except OSError:pass
             job.update(status='completed',progress=100,stats=st,thumbnails=old.get('thumbnails'),pauseGuard=old.get('pauseGuard'),gcode=str(folder/'resultado.gcode'),output=str(folder/'resultado.3mf'),gcodeSha256=old['gcodeSha256'],outputSha256=old['outputSha256'],reusedFrom=old['id'],message='Laminado listo al instante: mismo proyecto y ajustes que un laminado anterior (resultado idéntico). Revisa las capas y envía a la impresora seleccionada.')
             (folder/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
            return True
        return False
    def _mixed_input(self,input_file,item):
        """057: copia para Snapmaker Orca (se declara suya y lleva imágenes de la placa) y primera posición de la torre,
        lejos de las piezas con el tamaño que suele tener con mezclas (se corrige con la medida real tras laminar)."""
        import mezcla_motor as mm
        bed=item['report'].get('bedSize') or [270,270]
        box,images=mm.thumbnails(input_file,bed)
        adapted=input_file.with_name('entrada_snapmaker.3mf');mm.adapt(input_file,adapted,images)
        t=(item['report'].get('towerPlacement') or {})
        self._mixed_box=box
        if box and t and not t.get('chosenByUser'):
            pos=mm.place_tower({'tower':[0,0,90,120],'parts':box},bed,(6,6))
            if pos:
                moved=adapted.with_name('entrada_snapmaker_t.3mf');mm.set_tower(adapted,moved,*pos);adapted=moved
        return adapted
    def _run_mixed(self,uid,pid,args,folder,output):
        """057: con mezclas la torre crece mucho. Se mide en el G-code; si choca o se sale de la cama se recoloca con su
        tamaño real y se lamina otra vez (como máximo 2 veces más). El motor sigue comprobando colisiones."""
        import mezcla_motor as mm
        bed=(self.jobs[uid].get('report') or {}).get('bedSize') or [270,270]
        box=self.jobs[uid].get('partsBox');edge_tried=False
        for attempt in range(3):
            self._run(uid,pid,args,folder,output)
            job=self.jobs[uid]
            if not job.get('_engineComplete'):
                # Choque de la torre sin G-code que medir: una vez, junto al borde de la cama con más espacio libre.
                spot=mm.edge_spot(box,bed) if 'conflicto' in str(job.get('message','')) and not edge_tried else None
                if not spot:
                    if 'conflicto' in str(job.get('message','')):
                        with self.lock:job['message']='La torre de purga de estas mezclas es más grande que con colores normales y choca con las piezas en esta placa. Deja libre un lado de la cama (unos 90 mm) o reduce o separa las piezas. (Orca -101)';(folder/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
                    return
                edge_tried=True;nxt=Path(args[-1]).with_name('entrada_snapmaker_b%d.3mf'%attempt);mm.set_tower(args[-1],nxt,*spot);args[-1]=str(nxt)
                with self.lock:job.update(status='running',progress=0,message='Laminando · la torre de las mezclas no cabía ahí: se prueba junto al borde libre de la cama');self.running[pid]=uid
                continue
            gc=folder/'plate_1.gcode'
            try:boxes=mm.measure(gc) if gc.is_file() else {}
            except OSError:boxes={}
            if mm.tower_ok(boxes,bed):return
            t=boxes['tower'];size='%.0f × %.0f mm'%(t[2]-t[0],t[3]-t[1])
            try:
                with zipfile.ZipFile(args[-1]) as z:c=json.loads(z.read('Metadata/project_settings.config'));origin=(float(c['wipe_tower_x'][0]),float(c['wipe_tower_y'][0]))
            except (OSError,KeyError,ValueError,IndexError):origin=(t[0],t[1])
            pos=mm.place_tower(boxes,bed,origin) if attempt<2 else None
            if not pos:
                with self.lock:
                    job.pop('_engineComplete',None);job.update(status='failed',message='La torre de purga de estas mezclas mide '+size+' y no cabe en la cama junto a las piezas. Separa o reduce las piezas, o usa menos mezclas en esta placa.');self.running.pop(pid,None)
                    (folder/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
                return
            nxt=Path(args[-1]).with_name('entrada_snapmaker_%d.3mf'%(attempt+1));mm.set_tower(args[-1],nxt,*pos);args[-1]=str(nxt)
            with self.lock:job.pop('_engineComplete',None);job.update(status='running',progress=0,message='Laminando · la torre de las mezclas mide '+size+': se coloca en un sitio libre y se lamina otra vez');self.running[pid]=uid
    def _run_integrated(self,uid,pid,args,folder,output,thumbnails=False):
        (self._run_mixed if self.jobs[uid].get('engine')=='snapmaker' else self._run)(uid,pid,args,folder,output)
        with self.lock:
            job=self.jobs[uid];complete=job.pop('_engineComplete',False)
            if complete:job['message']='Laminando · preparando el archivo para la impresora'
        if not complete:return
        # 062: leer, proteger, medir y firmar el G-code (decenas de MB) se hace fuera del candado del servicio. Antes, con un
        # archivo grande, todas las demás peticiones esperaban detrás y la pantalla mostraba «El servicio tardó demasiado».
        work=dict(job);result={}
        try:
            with zipfile.ZipFile(output) as z:
                files=[n for n in z.namelist() if n.lower().endswith('.gcode')]
                if len(files)!=1:raise ValueError('El resultado debe contener una sola placa para enviar desde este panel')
                gcode=folder/'resultado.gcode';gcode.write_bytes(z.read(files[0]))
            if thumbnails:
                # 062: Klipper rechaza una pausa justo después de una pieza excluida; se protege cada pausa.
                import pausa_klipper
                if pausa_klipper.is_klipper(gcode):
                    pausa_klipper.guard(gcode);result['pauseGuard']=True
                    # 063: calefactor de cámara (Panda Breath / DragonBreath), solo si está activado en Accesorios.
                    import accesorios
                    done=accesorios.chamber(gcode,work.get('accessories'))
                    if done is not None:result['chamber']=done
                # Printers that receive plain G-code show the plate preview Orca rendered into the 3MF.
                # A failure here only leaves the printer's default image; the print data is unchanged.
                try:
                    from gcode_thumbnails import embed
                    result['thumbnails']=embed(gcode,output)
                except Exception as e:result['thumbnails']=dict(ok=False,embedded=[],reason=str(e))
            from gcode_stats import read as gcode_stats
            before=dict(work);tower_from_orca(work,gcode);result.update({k:v for k,v in work.items() if before.get(k) is not v})
            import gcode_stats as _gs;_st=gcode_stats(gcode)
            try:_st.update(_gs.tower(gcode,_st))  # 064: consumo de la torre de purga
            except OSError:pass
            result.update(status='completed',progress=100,stats=_st,gcode=str(gcode),gcodeSha256=hashlib.sha256(gcode.read_bytes()).hexdigest(),outputSha256=hashlib.sha256(output.read_bytes()).hexdigest(),message='Laminado terminado. Revisa las capas y envía a la impresora seleccionada.')
        except (ValueError,OSError) as e:result=dict(status='failed',message=str(e))
        with self.lock:
            job=self.jobs[uid];job.update(result)
            self.running.pop(pid,None)
            (folder/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
    def artifact(self,uid,kind):
        job=self.jobs.get(uid)
        if kind=='delivery':
            if not job or not job.get('transfer'):raise ValueError('No hay un envío registrado para este trabajo')
            path=self.directory/'laminados'/uid/'diagnostico_envio.json'
            path.write_text(json.dumps(dict(job=uid,printer=job.get('printer'),model=job.get('model'),name=job.get('name'),gcodeSha256=job.get('gcodeSha256'),outputSha256=job.get('outputSha256'),transfer=job['transfer'],previousAttempts=job.get('transferAttempts',[])),ensure_ascii=False,indent=2),encoding='utf8')
            return path
        if kind=='log':
            if not job:raise ValueError('Trabajo no válido')
            folder=self.directory/'laminados'/uid;combined=folder/'diagnostico_motor.log'
            combined.write_text('\n\n'.join(p.name+'\n'+p.read_text(encoding='utf8',errors='replace') for p in [folder/'motor.log',folder/'result.json',*sorted(folder.glob('[0-9]*.log'))] if p.is_file()),encoding='utf8')
            return combined
        if not job or job['status']!='completed':raise ValueError('El laminado todavía no ha terminado')
        if kind not in ('output','gcode'):raise ValueError('Archivo no válido')
        return existing_path(job.get(kind,''))
    def layers(self,uid,project=None,printer=None,plate=None):
        from gcode_preview import parse
        job=self.jobs.get(uid,{})
        if plate is not None and job.get('report',{}).get('plate','1')!=plate:raise ValueError('El laminado pertenece a otra placa')
        if printer is not None and job.get('printer')!=printer:raise ValueError('El laminado pertenece a otra impresora')
        if project is not None:
            if job.get('schemaVersion') not in (13,14,15,17):raise ValueError('Este resultado es de una revisión anterior. Vuelve a laminar para aplicar las correcciones.')
            source=existing_path(project,{'.3mf','.stl','.obj'})
            if not source.is_relative_to(self.directory/'proyectos'):raise ValueError('Abre el proyecto original antes de ver sus capas')
            with source.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            if job.get('report',{}).get('sourceSha256')!=digest:raise ValueError('Este laminado pertenece a otro archivo. Abre su proyecto original.')
        path=self.artifact(uid,'gcode')
        stamp=(path.stat().st_mtime_ns,path.stat().st_size,job.get('gcodeSha256'))
        if not hasattr(self,'preview_cache'):self.preview_cache={}
        cached=self.preview_cache.get(uid)
        if cached and cached[0]==stamp:return cached[1]
        if job.get('gcodeSha256'):
            with path.open('rb') as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=job['gcodeSha256']:raise ValueError('El G-code cambió fuera del programa. Vuelve a laminar el proyecto.')
        result=parse(path,job['report']['colors'],dict(job=uid,name=job['name'],sourceSha256=job.get('report',{}).get('sourceSha256'),bed=job.get('report',{}).get('bed',[270,270,270]),printer=job.get('printer')))
        source_heights=job.get('report',{}).get('sourcePauses',[])
        for event in result['pauseEvents']:
            event['origin']='original' if any(event['layer']==min(range(1,len(result['layers'])+1),key=lambda n:abs(result['layers'][n-1]['z']-z)) for z in source_heights) else 'added'
        job['pauses']=result['pauses'] # Commands in this G-code are authoritative, not a stale record.
        self.preview_cache[uid]=(stamp,result)
        return result

    def start_operation(self,printer,payload,action='slice'):
        if action not in ('slice','gui','editor'):raise ValueError('Operación desconocida')
        if payload.get('reviewed') is not True:raise ValueError('Revisa boquilla, material y correspondencia de slots antes de preparar')
        with self.lock:
            if printer['id'] in self.preparing or printer['id'] in self.running:raise ValueError('Esta impresora ya tiene una preparación o laminado en curso')
            uid=uuid.uuid4().hex;request=json.loads(json.dumps(payload))
            self.operations[uid]=dict(id=uid,printer=printer['id'],state='running',stage='queued',message='Preparando proyecto',percent=0,created=time.time())
            self.preparing[printer['id']]=uid
        def update(stage,message,percent=None):
            with self.lock:
                self.operations[uid].update(stage=stage,message=message)
                if percent is not None:self.operations[uid]['percent']=percent
        def work():
            try:
                update('geometry','Leyendo geometría completa y perfiles de destino',10)
                prepared=self.prepare(printer,request,progress=update)['prepared']
                update('engine','Iniciando el motor de laminado' if action=='slice' else 'Abriendo el proyecto de destino',90)
                if action=='slice':result=self.slice_prepared(printer,prepared['id'])
                elif action=='gui':result=self.open_gui('orca',prepared['path'])
                else:result=dict(ok=True,preparedForNativeEditor=True)
                with self.lock:
                    self.preparing.pop(printer['id'],None)
                    self.operations[uid].update(state='completed',stage='complete',message='Laminado iniciado' if action=='slice' else 'Proyecto preparado abierto en Orca',percent=100,prepared=prepared,result=result)
            except Exception as error:
                import traceback
                try:
                    folder=self.directory/'diagnosticos';folder.mkdir(exist_ok=True);(folder/('preparacion-'+uid+'.log')).write_text(traceback.format_exc(),encoding='utf8')
                except OSError:pass
                with self.lock:
                    self.preparing.pop(printer['id'],None)
                    self.operations[uid].update(state='failed',stage='error',message=str(error),errorType=type(error).__name__)
            finally:
                with self.lock:self.preparing.pop(printer['id'],None)
        threading.Thread(target=work,name='Imaquina-prepare-'+uid[:8],daemon=True).start()
        return dict(ok=True,operation=uid)

    def operation(self,uid):
        with self.lock:
            if uid not in self.operations:raise ValueError('La preparación solicitada no está disponible')
            return dict(ok=True,operation=json.loads(json.dumps(self.operations[uid])))

    def save_profile(self,printer,payload):
        slot=payload.get('slot',0)
        if type(slot) is not int or not 0<=slot<32:raise ValueError('Slot no válido')
        saved=self.catalog.save_personal(printer.get('model',''),payload.get('machine'),payload.get('base'),payload.get('kind'),payload.get('name'),payload.get('values'),payload.get('replace'))
        with self.lock:
            binding=self.config['bindings'].setdefault(printer['id'],dict(engine='orca',profiles={},model=printer.get('model','')))
            binding['machine']=payload['machine']
            if payload['kind']=='process':binding['process']=saved['id']
            else:
                values=binding.setdefault('filaments',[])
                while len(values)<=slot:values.append('')
                values[slot]=saved['id']
            self.persist()
        return saved

    def scene_file(self,path,progress=None):
        from mesh_io import write_scene
        source=existing_path(path,{'.3mf','.stl','.obj'})
        if not source.is_relative_to(self.directory/'proyectos'):raise ValueError('Abre el proyecto desde Abrir proyecto')
        dest=source.parent/'vista-v64.mesh'  # 064: la cabecera lleva qué cambia cada modificador
        for old in source.parent.glob('vista-v[0-9]*.mesh'):
            if old!=dest:
                try:old.unlink()
                except OSError:pass
        with self.scene_lock:
            if dest.is_file() and dest.stat().st_mtime_ns>=source.stat().st_mtime_ns:return dest
            with source.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            cache=self.directory/'scene-cache';cache.mkdir(exist_ok=True);cached=cache/(digest+'-v64.mesh')
            temp=dest.with_suffix('.pending')
            if cached.is_file():
                shutil.copyfile(cached,temp);os.replace(temp,dest)
                if progress:progress('scene','Vista completa recuperada de caché',dest.stat().st_size)
                return dest
            data=self.model(source,progress=progress)
            try:
                write_scene(data,temp,progress);os.replace(temp,dest)
                tmp_cache=cached.with_suffix('.pending');shutil.copyfile(dest,tmp_cache);os.replace(tmp_cache,cached)
                # Bound reproducible disk cache, keeping the current full scene.
                others=sorted((p for p in cache.glob('*-v[0-9]*.mesh') if p!=cached),key=lambda p:p.stat().st_mtime,reverse=True)
                total=cached.stat().st_size
                for i,p in enumerate(others):
                    total+=p.stat().st_size
                    if i>=3 or total>2_000_000_000:p.unlink(missing_ok=True)
            except Exception:
                temp.unlink(missing_ok=True);raise
        return dest

    def import_project(self,path,initial):
        uid=uuid.uuid4().hex;self.operations[uid]=dict(id=uid,state='running',stage='mesh',message='Leyendo mallas y componentes',percent=0,created=time.time())
        initial.update(importStatus='loading',operation=uid)
        metadata=Path(path).parent/'proyecto.json';metadata.write_text(json.dumps(initial,ensure_ascii=False),encoding='utf8')
        # 029: avance real en % (antes solo cambiaba el mensaje y la barra quedaba en 0 % y parecía trabada).
        # Lectura 2-40 % según los bytes del modelo leídos; conversión 40-80 % (project_model informa 20-80);
        # vista 3D 80-98 % según los bytes escritos (estimación asintótica: nunca llega al 100 % antes de terminar).
        try:
            src=Path(path)
            if zipfile.is_zipfile(src):
                with zipfile.ZipFile(src) as z:total=sum(i.file_size for i in z.infolist() if i.filename.lower().endswith('.model')) or src.stat().st_size
            else:total=src.stat().st_size
        except OSError:total=1
        total=max(1,total)
        read=dict(base=0,last=0,name='')
        def progress(stage,message,count=0):
            if stage=='mesh':
                # cada archivo .model del 3MF cuenta desde 0: se acumulan para medir sobre el total
                if message!=read['name']:read['base']+=read['last'];read['name']=message;read['last']=0
                read['last']=count;pct=2+38*min(1,(read['base']+count)/total)
            elif stage=='geometry':pct=40+40*max(0,min(1,(count-20)/60))
            elif stage=='scene':pct=80+18*(1-math.exp(-count/(total*.6)))
            else:pct=None
            with self.lock:
                op=self.operations[uid];op.update(stage=stage,message=message,bytesProcessed=count)
                if pct is not None:op['percent']=max(op.get('percent') or 0,round(pct,1))
        def work():
            try:
                scene=self.scene_file(path,progress)
                with scene.open('rb') as stream:
                    size=struct.unpack('<I',stream.read(4))[0];data=json.loads(stream.read(size))
                result=dict(initial,importStatus='ready',parts=len(data['parts']),sourceModel=data['sourceModel'],dimensions=data['dimensions'],notice='Geometría completa cargada; selecciona el destino')
                metadata.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
                with self.lock:self.operations[uid].update(state='completed',project=result,message='Modelo cargado',percent=100)
            except Exception as e:
                result=dict(initial,importStatus='failed',error=str(e));metadata.write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
                with self.lock:self.operations[uid].update(state='failed',message='No se pudo cargar el modelo: '+str(e))
        threading.Thread(target=work,name='Imaquina-import-'+uid[:8],daemon=True).start()
        return dict(ok=True,project=initial,operation=uid)

def tower_from_orca(job,gcode):
    """045: Orca vuelve a meter la torre en la cama con su propia huella (nervios, borde, cono). Si la movió respecto a donde la
    dejó el usuario, el informe dice dónde quedó de verdad y se avisa. No cambia el G-code."""
    t=(job.get('report') or {}).get('towerPlacement')
    if not t or not t.get('chosenByUser'):return
    try:
        with open(gcode,'rb') as f:
            f.seek(0,2);f.seek(max(0,f.tell()-600000));tail=f.read().decode('utf8','ignore')
        found={k:float(re.search(r'^; '+k+r' = ([-0-9.]+)',tail,re.M).group(1)) for k in ('wipe_tower_x','wipe_tower_y')}
    except (OSError,AttributeError,ValueError):return
    x,y=found['wipe_tower_x'],found['wipe_tower_y']
    if abs(x-t['x'])>.5 or abs(y-t['y'])>.5:
        t.update(orcaX=round(x,1),orcaY=round(y,1),movedByOrca=True)
        job['report'].setdefault('warnings',[]).append(dict(slot=0,kind='tower-moved',text='Orca acercó la torre de purga para que quepa en la cama con su borde y sus nervios: quedó en X %.0f, Y %.0f mm (la pusiste en X %.0f, Y %.0f). Si la quieres en otro sitio, apártala un poco más del borde en el editor.'%(x,y,t['x'],t['y'])))
