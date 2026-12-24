"""Explicit layer pauses in both generated G-code artifacts, with reversible edits."""
import bisect,hashlib,json,os,re,shutil,zipfile
from pathlib import Path

# 051: añadir o quitar una pausa ya no vuelve a leer todo el G-code (tardaba 20-55 s). La posición de cada capa se toma
# de la vista de capas que ya se preparó, se guarda junto a sin_pausas.gcode y la vista nueva reutiliza los mismos
# recorridos (una pausa no mueve la boquilla). Si falta algo de eso, se lee el archivo como antes.
LINES=('startLine','insertAfterLine','firstExtrusionLine')
def _before(l):return (l['insertAfterLine']+1) if l['insertAfterLine'] is not None else l['firstExtrusionLine'] or l['startLine']+1
def _preview(code,sha):
    if not sha:return None
    meta=code.with_name('vista-v19-'+sha[:16]+'.json');binary=meta.with_suffix('.bin')
    try:
        data=json.loads(meta.read_text(encoding='utf8'));m=data['metadata']
        if data['stamp'][1]!=code.stat().st_size or data['stamp'][2]!=sha or binary.stat().st_size!=m['segments']*m['recordBytes']:return None
        return data,binary
    except (OSError,ValueError,KeyError,TypeError,IndexError):return None
def _digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def _layout_file(original):return original.with_name('sin_pausas.capas.json')
def _read_layout(original):
    try:
        data=json.loads(_layout_file(original).read_text(encoding='utf8'))
        if data.get('version')==1 and data.get('size')==original.stat().st_size and data.get('sha256')==_digest(original):return data['layers']
    except (OSError,ValueError,KeyError,TypeError):pass
    return None
def _write_layout(original,layers):
    keep=[{k:l.get(k) for k in ('z','number')+LINES} for l in layers]
    for l in keep:l['pauseBeforeLine']=_before(l)
    temp=_layout_file(original).with_suffix('.pending')
    temp.write_text(json.dumps(dict(version=1,size=original.stat().st_size,sha256=_digest(original),layers=keep)),encoding='utf8');os.replace(temp,_layout_file(original))
    return keep
def _origin(layers,heights,n):
    return 'original' if layers and any(n==min(range(1,len(layers)+1),key=lambda k:abs(layers[k-1]['z']-z)) for z in heights) else 'added'

def apply(engines,uid,layers):
    if not isinstance(layers,list) or any(type(v) is not int or v<1 for v in layers):raise ValueError('Capas de pausa no válidas')
    layers=sorted(set(layers))
    with engines.lock:
        job=engines.jobs.get(uid)
        if not job or job.get('status')!='completed' or not job.get('gcode'):raise ValueError('Espera a que termine el laminado')
        if job.get('transfer',{}).get('status') in ('sending','verifying','uploaded','start-requested','started','start-rejected','uncertain'):raise ValueError('Este archivo ya se envió. Lamina un trabajo nuevo antes de modificarlo.')
        command=job.get('report',{}).get('pauseCommand','').strip()
        if command not in ('M600','M601','M25','PAUSE','M400 U1'):raise ValueError('El perfil de destino no tiene una pausa compatible identificada')
        code=Path(job['gcode']);archive=Path(job['output']);original=code.with_name('sin_pausas.gcode');original_archive=archive.with_name('sin_pausas.3mf')
        for file,key in [(code,'gcodeSha256'),(archive,'outputSha256')]:
            if job.get(key):
                with file.open('rb') as inp:
                    if hashlib.file_digest(inp,'sha256').hexdigest()!=job[key]:raise ValueError('El archivo cambió fuera del programa. Vuelve a laminar antes de añadir pausas.')
        previous=_preview(code,job.get('gcodeSha256'))
        layout=None
        if not original.exists() or job.get('pauseSchemaVersion')!=3:
            baseline=original if original.exists() else code
            known=previous[0]['metadata'] if previous and baseline==code else None
            if known:pause_lines=set(known['pauseLines'])
            else:
                from gcode_preview import parse
                pause_lines=set(parse(baseline,job.get('report',{}).get('colors',[]),sink=False)['pauseLines'])
            clean=original.with_name('baseline-clean.pending');removed=[]
            with baseline.open('r',encoding='utf8',errors='replace') as src,clean.open('w',encoding='utf8',newline='') as dst:
                for number,line in enumerate(src,1):
                    if number not in pause_lines and not line.strip().startswith((';PAUSE_PRINT','; pause print','; IMAQUINA_PAUSE_')) and 'IMAQUINA_PAUSE_GUARD' not in line:dst.write(line)
                    else:removed.append(number)
            os.replace(clean,original)
            if not original_archive.exists():shutil.copyfile(archive,original_archive)
            if known:
                moved=[dict(l) for l in known['layers']]
                for l in moved:
                    for k in LINES:
                        if l.get(k) is not None:l[k]-=bisect.bisect_left(removed,l[k])
                layout=_write_layout(original,moved)
        import xml.etree.ElementTree as ET
        if layout is None:layout=_read_layout(original)
        if layout is None:
            from gcode_preview import parse
            layout=_write_layout(original,parse(original,job.get('report',{}).get('colors',[]),sink=False)['layers'])
        heights=layout;count=len(heights)
        if layers and max(layers)>count:raise ValueError('La pausa está fuera de las capas del archivo')
        insertions={}
        for layer_number in layers:insertions.setdefault(heights[layer_number-1]['pauseBeforeLine'],[]).append(layer_number)
        temp=code.with_name(code.name+'.pause.pending')
        def pause_block(dst,n):
            # 062: en Klipper, la misma protección que en las pausas del proyecto (pausa_klipper).
            guard=__import__('pausa_klipper').block() if job.get('pauseGuard') else ''
            dst.write('; IMAQUINA_PAUSE_BEGIN LAYER='+str(n)+' Z='+str(heights[n-1]['z'])+' BEFORE_LAYER='+str(n)+'\n'+guard+command+'\n; IMAQUINA_PAUSE_END\n')
        last=0
        with original.open('r',encoding='utf8',errors='replace') as src,temp.open('w',encoding='utf8',newline='') as dst:
            for last,line in enumerate(src,1):
                for n in insertions.get(last,[]):pause_block(dst,n)
                dst.write(line)
            for n in insertions.get(last+1,[]):pause_block(dst,n)
        pause_xml=ET.Element('custom_gcodes_per_layer');plate=ET.SubElement(pause_xml,'plate');ET.SubElement(plate,'plate_info',id='1')
        for number in layers:ET.SubElement(plate,'layer',top_z=str(heights[number-1]['z']),type='1',extruder='0',color='',extra='',gcode=command)
        ET.SubElement(plate,'mode',value='MultiAsSingle')
        with temp.open('rb') as inp:digest=hashlib.file_digest(inp,'md5').hexdigest()
        new_archive=archive.with_name(archive.name+'.pause.pending')
        backup_code=code.with_name(code.name+'.pause-backup');backup_archive=archive.with_name(archive.name+'.pause-backup')
        try:
            with zipfile.ZipFile(original_archive) as old,zipfile.ZipFile(new_archive,'w',zipfile.ZIP_DEFLATED) as new:
                for info in old.infolist():
                    if info.filename=='Metadata/custom_gcode_per_layer.xml':continue
                    if info.filename.endswith('.gcode'):
                        with new.open(info.filename,'w',force_zip64=True) as out,temp.open('rb') as inp:shutil.copyfileobj(inp,out)
                    elif info.filename.endswith('.gcode.md5'):new.writestr(info.filename,digest)
                    else:
                        with old.open(info) as inp,new.open(info,'w',force_zip64=True) as out:shutil.copyfileobj(inp,out)
                new.writestr('Metadata/custom_gcode_per_layer.xml',ET.tostring(pause_xml,encoding='utf-8'))
                new.writestr('Metadata/imaquina_pauses.json',json.dumps(dict(layers=layers,command=command)))
            os.replace(code,backup_code);os.replace(archive,backup_archive)
            os.replace(new_archive,archive);os.replace(temp,code)
        except Exception:
            if backup_code.exists():os.replace(backup_code,code)
            if backup_archive.exists():os.replace(backup_archive,archive)
            temp.unlink(missing_ok=True);new_archive.unlink(missing_ok=True);raise
        backup_code.unlink(missing_ok=True);backup_archive.unlink(missing_ok=True)
        with code.open('rb') as f:job['gcodeSha256']=hashlib.file_digest(f,'sha256').hexdigest()
        with archive.open('rb') as f:job['outputSha256']=hashlib.file_digest(f,'sha256').hexdigest()
        origins={n:_origin(heights,job.get('report',{}).get('sourcePauses',[]),n) for n in layers}
        try:_derive_preview(previous,code,job['gcodeSha256'],heights,insertions,layers,command,origins)
        except Exception:pass  # la vista se prepara leyendo el archivo, como antes
        job['pauseSchemaVersion']=3;job['pauses']=layers;job['message']='Pausas aplicadas: '+(', '.join(map(str,layers)) if layers else 'ninguna')
        (code.parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
        return dict(ok=True,layers=layers,command=command,events=[dict(layer=n,z=heights[n-1]['z'],beforeLayer=n,afterLayer=n-1,origin=origins[n]) for n in layers])

def _derive_preview(previous,code,sha,heights,insertions,layers,command,origins):
    """Vista de capas del G-code con las pausas nuevas: mismos recorridos, solo cambian los números de línea y las pausas."""
    if not previous:return
    data,binary=previous;m=json.loads(json.dumps(data['metadata']))
    if len(m['layers'])!=len(heights):return
    points=sorted(p for p,ns in insertions.items() for _ in ns)  # cada pausa añade 3 líneas antes de la línea p
    shift=lambda x:None if x is None else x+3*bisect.bisect_right(points,x)
    for old,base in zip(m['layers'],heights):
        for k in LINES:old[k]=shift(base.get(k))
        old['pauseBeforeLine']=_before(old)
    lines,events=[],[]
    for n in layers:
        p=heights[n-1]['pauseBeforeLine'];line=p+3*bisect.bisect_left(points,p)+1+3*insertions[p].index(n)
        lines.append(line);events.append(dict(layer=n,line=line,nozzleZ=None,command=command,z=heights[n-1]['z'],beforeLayer=n,afterLayer=n-1,origin=origins[n]))
    m.update(pauses=list(layers),pauseLines=lines,pauseEvents=events)
    st=code.stat();target=code.with_name('vista-v19-'+sha[:16]+'.bin');meta=target.with_suffix('.json')
    if target.resolve()!=binary.resolve():
        target.unlink(missing_ok=True)
        try:os.link(binary,target)
        except OSError:shutil.copyfile(binary,target)
    temp=meta.with_suffix('.pending');temp.write_text(json.dumps(dict(stamp=[st.st_mtime_ns,st.st_size,sha,'packed19'],metadata=m)),encoding='utf8');os.replace(temp,meta)
