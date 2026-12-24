"""Explicit file delivery. Uses local printer credentials; never retries a print."""
import urllib.error,re
import base64,hashlib,io,json,threading,time,urllib.request,uuid,zipfile
from flashforge_http import upload as ff_upload
PROGRESS=threading.local()
from pathlib import Path

def multipart(field,name,data,fields=None):
    boundary='Imaquina'+uuid.uuid4().hex;pieces=[]
    for key,value in (fields or {}).items():pieces.append(('--'+boundary+'\r\nContent-Disposition: form-data; name="'+key+'"\r\n\r\n'+str(value)+'\r\n').encode())
    pieces.extend([('--'+boundary+'\r\nContent-Disposition: form-data; name="'+field+'"; filename="'+name+'"\r\nContent-Type: application/octet-stream\r\n\r\n').encode(),data,('\r\n--'+boundary+'--\r\n').encode()])
    return b''.join(pieces),'multipart/form-data; boundary='+boundary

def request(url,headers=None,data=None,method=None):
    headers=dict(headers or {});callback=getattr(PROGRESS,'callback',None)
    if data is not None and callback and (headers.get('Content-Type','').startswith('multipart/') or method=='PUT'):
        original=data;headers['Content-Length']=str(len(original))
        def chunks():
            sent=0
            while sent<len(original):
                chunk=original[sent:sent+65536];yield chunk;sent+=len(chunk);callback(sent,len(original))
        data=chunks()
    req=urllib.request.Request(url,headers=headers,data=data,method=method or ('POST' if data is not None else 'GET'))
    # Do not forward a printer's credentials through redirects or system proxies.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)
    try:
        with opener.open(req,timeout=90) as r:
            raw=r.read(1_000_000)
            if not 200<=r.status<300:raise ValueError('La impresora rechazó el archivo')
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as error:
        body=error.read(4096).decode('utf8',errors='replace')
        secrets=[str(v) for k,v in headers.items() if k.lower() in ('checkcode','serialnumber','x-api-key','authorization') and v]
        if isinstance(data,bytes):
            try:secrets.extend(str(v) for k,v in json.loads(data).items() if k.lower() in ('checkcode','serialnumber','apikey') and v)
            except (ValueError,AttributeError,UnicodeError):pass
        for secret in secrets:body=body.replace(secret,'[oculto]')
        body=' '.join(re.sub('<[^>]+>',' ',body).split())[:800]
        raise ValueError('HTTP '+str(error.code)+' en '+urllib.parse.urlsplit(url).path+(': '+body if body else ': la impresora no proporcionó detalle')) from None
    except (urllib.error.URLError,OSError) as error:
        reason=getattr(error,'reason',error);code=getattr(reason,'winerror',None) or getattr(reason,'errno',None)
        raise ValueError('Conexión fallida en '+urllib.parse.urlsplit(url).path+(' (código '+str(code)+')' if code else '')+': '+type(reason).__name__+'. Revisa la recepción antes de repetir; no se reintentará el inicio.') from None

def printer_films(printer):
    from impresion_opciones import support
    return support(printer)['timelapse']=='printer'

def transfer(printer,path,name,start=False,report=None,before_start=None):
    report=report or {};options=report.get('printOptions') or {}
    capabilities(printer)
    flag=lambda key:'true' if start and options.get(key) else 'false'
    from fleet_transport import ip
    host=ip(printer['ip']);protocol=printer.get('protocol');data=None if protocol=='flashforge' else Path(path).read_bytes()
    if protocol=='moonraker':
        base=f"http://{host}:{int(printer.get('port',7125))}"
        headers={'X-Api-Key':printer['apiKey']} if printer.get('apiKey') else {}
        body,mime=multipart('file',name,data,{'root':'gcodes','print':'false'})
        response=request(base+'/server/files/upload',dict(headers,**{'Content-Type':mime}),body)
        item=response.get('result',response).get('item',{})
        if item.get('path')!=name:raise ValueError('Moonraker no confirmó el nombre del archivo enviado')
        if start:
            if before_start:before_start()
            from profile_catalog import canonical
            if options and canonical(printer.get('model','')) =='snapmakeru1':
                # 039: lo que eligió la persona (timelapse, flujo y cama). Si la impresora no lo acepta, no se inicia nada.
                from impresion_opciones import u1_command
                try:request(base+'/printer/gcode/script',dict(headers,**{'Content-Type':'application/json'}),json.dumps({'script':u1_command(options,report.get('activeSlots',[]))}).encode())
                except ValueError as error:raise ValueError('La impresora no aceptó las opciones elegidas y no se inició la impresión ('+str(error)+')') from None
            request(base+'/printer/print/start',dict(headers,**{'Content-Type':'application/json'}),json.dumps({'filename':name}).encode())
        return dict(status='start-requested' if start else 'uploaded',remote=name,message='Inicio solicitado; confirma el estado en Monitor.' if start else 'Archivo aceptado por Moonraker. Puedes iniciarlo desde la impresora.')
    if protocol=='flashforge':
        from profile_catalog import canonical
        creator5=canonical(printer.get('model','')) in ('flashforgecreator5','flashforgecreator5pro') or printer.get('flashforgeFamily')=='creator5'
        headers={'serialNumber':str(printer.get('serial','')),'checkCode':str(printer.get('code','')),'fileSize':str(Path(path).stat().st_size),'printNow':'false','levelingBeforePrint':flag('level'),'flowCalibration':flag('flow'),'firstLayerInspection':'false','timeLapseVideo':flag('timelapse') if printer_films(printer) else 'false','useMatlStation':'true' if report.get('singleExtruderMultiMaterial') else 'false','gcodeToolCnt':str(len(report.get('activeSlots',[]))),'Expect':'100-continue','materialMappings':base64.b64encode(json.dumps(flashforge_mappings(report)).encode()).decode()}
        if creator5:
            headers.pop('firstLayerInspection',None)
            # C5 retains upload mappings across jobs. Bind them only in printGcode.
            headers.pop('materialMappings',None)
        # 027: AD5X (y demás Flashforge salvo Creator 5) inician como OrcaSlicer y Flash Studio: «printNow» en la misma
        # subida; la impresora empieza al terminar de recibir y validar el archivo. Antes se subía sin iniciar, se buscaba
        # el archivo en /gcodeList y, como la AD5X no lo listaba igual, nunca se pedía el inicio.
        now_start=bool(start and not creator5)
        if now_start:
            if before_start:before_start()
            headers['printNow']='true'
        response=ff_upload(f'http://{host}:{int(printer.get("uploadPort",8898))}',Path(path),name,headers,getattr(PROGRESS,'callback',None))
        if response.get('code')!=0:raise ValueError('Flashforge rechazó el envío: '+str(response.get('message','Verifica el acceso LAN')))
        listed=flashforge_confirm(printer,name,Path(path).stat().st_size,strict=bool(start and creator5))
        if now_start:
            return dict(delivery_result(name,True),verifiedOnPrinter=bool(listed and listed['found']),listed=(listed or {}).get('names',[]),startMode='printNow',
                        message='Archivo recibido por la impresora con la orden de imprimir al recibirlo. Esperando que confirme el inicio (calentamiento o impresión).')
        if listed is not None and not listed['found']:
            return dict(delivery_result(name,False),verifiedOnPrinter=False,listed=listed['names'],
                        message='La impresora aceptó el archivo (respuesta correcta), pero no lo mostró en su lista de archivos. Búscalo en su pantalla.')
        if start:
            if before_start:before_start()
            payload=dict(serialNumber=str(printer.get('serial','')),checkCode=str(printer.get('code','')),fileName=name,levelingBeforePrint=bool(options.get('level')),firstLayerInspection=False,flowCalibration=bool(options.get('flow')),timeLapseVideo=bool(options.get('timelapse')) and printer_films(printer),useMatlStation=bool(report.get('singleExtruderMultiMaterial')),gcodeToolCnt=len(report.get('activeSlots',[])),materialMappings=flashforge_mappings(report))
            if creator5:
                for key in ('useMatlStation','gcodeToolCnt','firstLayerInspection'):payload.pop(key,None)
            result=request(f'http://{host}:{int(printer.get("uploadPort",8898))}/printGcode',{'Content-Type':'application/json'},json.dumps(payload).encode())
            if result.get('code')!=0:raise ValueError('Archivo recibido, pero Flashforge rechazó el inicio: '+str(result.get('message',result.get('msg','sin detalle'))))
        return dict(delivery_result(name,start),verifiedOnPrinter=True)
    if protocol=='creality':
        body,mime=multipart('file',name,data,{'path':''})
        headers={'Content-Type':mime}
        if printer.get('apiKey'):headers['Authorization']='Bearer '+printer['apiKey']
        response=request(f'http://{host}:{int(printer.get("uploadPort",80))}/upload/'+name,headers,body)
        if response.get('error') or response.get('code',0) not in (0,200):raise ValueError('Creality no confirmó el archivo')
        if start:
            if before_start:before_start()
            creality_start(printer,name,report)
        return delivery_result(name,start)
    if protocol=='bambu':
        from fleet_bambu import ImplicitTLS,context,settings
        host,serial,code=settings(printer)
        with ImplicitTLS(context=context()) as ftp:
            ftp.connect(host,990,timeout=30);ftp.login('bblp',code);ftp.prot_p()
            sent=0
            def progress(chunk):
                nonlocal sent
                sent+=len(chunk)
                if getattr(PROGRESS,'callback',None):PROGRESS.callback(sent,len(data))
            ftp.storbinary('STOR '+name,io.BytesIO(data),callback=progress)
        sequence=None
        if start:
            if before_start:before_start()
            sequence=bambu_start(printer,path,name,report)
        return dict(delivery_result(name,start),sequence=sequence)
    if protocol=='octoprint':
        body,mime=multipart('file',name,data,{'select':'true','print':'true' if start else 'false'})
        if start and before_start:before_start()
        request(f'http://{host}:{int(printer.get("port",80))}/api/files/local',{'X-Api-Key':printer.get('apiKey',''),'Content-Type':mime},body)
        return delivery_result(name,start)
    if protocol=='prusalink':
        headers={'Content-Type':'text/x.gcode','Overwrite':'?1'}
        if printer.get('apiKey'):headers['X-Api-Key']=printer['apiKey']
        if start:headers['Print-After-Upload']='?1'
        if start and before_start:before_start()
        url=f'http://{host}:{int(printer.get("port",80))}/api/v1/files/local/'+name
        if printer.get('authMode','digest')=='digest':
            manager=urllib.request.HTTPPasswordMgrWithDefaultRealm();manager.add_password(None,url,printer.get('username') or 'maker',printer.get('apiKey',''))
            
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args,**kwargs):return None
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPDigestAuthHandler(manager))
            with opener.open(urllib.request.Request(url,data=data,headers=headers,method='PUT'),timeout=90) as response:
                if not 200<=response.status<300:raise ValueError('PrusaLink rechazó el archivo')
        else:request(url,headers,data,method='PUT')
        return delivery_result(name,start)
    raise ValueError('Falta un adaptador de envío para este protocolo')


# Estados en los que la impresora puede empezar un trabajo nuevo (lectura del Monitor ya normalizada).
READY_STATES=('idle','ready','standby','complete','completed','cancelled')
STATE_NAMES={'printing':'imprimiendo','paused':'en pausa','error':'con error','unknown':'sin estado reportado','busy':'ocupada','offline':'desconectada'}

def moonraker_state(printer,timeout=3):
    """Consulta de solo lectura a Moonraker: estado de Klipper (webhooks) y del trabajo (print_stats)."""
    from fleet_transport import ip
    base=f"http://{ip(printer['ip'])}:{int(printer.get('port',7125))}"
    headers={'X-Api-Key':printer['apiKey']} if printer.get('apiKey') else {}
    req=urllib.request.Request(base+'/printer/objects/query?webhooks&print_stats',headers=headers)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req,timeout=timeout) as r:status=json.loads(r.read(200_000))['result']['status']
    return (status.get('webhooks') or {}),(status.get('print_stats') or {})

def start_readiness(b,printer):
    """None si se puede pedir el inicio; si no, el motivo concreto para el usuario. Nunca envía órdenes."""
    name=printer.get('name') or printer.get('model') or 'la impresora'
    if printer.get('protocol')=='moonraker':
        # Consulta directa en el momento del envío: no depende del ritmo de lectura del Monitor y distingue
        # Klipper listo (webhooks) del estado del último trabajo (print_stats: standby/complete/cancelled/error).
        try:wh,ps=moonraker_state(printer)
        except Exception:wh=None
        if wh is not None:
            if wh.get('state')!='ready':return f"Klipper de {name} no está listo (estado «{wh.get('state','desconocido')}»{': '+str(wh.get('state_message')).strip()[:160] if wh.get('state_message') else ''}). Revísalo en la impresora."
            st=ps.get('state','')
            if st in ('printing','paused'):return f"{name} está {STATE_NAMES.get(st,st)}. Espera a que termine antes de iniciar otro trabajo."
            return None
    r=b.READINGS.get(printer['id'],{})
    if not r:return f"Aún no hay lectura de {name}. Espera unos segundos a que el Monitor la conecte."
    if not r.get('ok'):return f"La última lectura de {name} falló ({str(r.get('error') or 'sin detalle')[:160]}). Comprueba la conexión antes de iniciar."
    age=(time.time()*1000-r.get('timestamp',0))/1000
    if not 0<=age<15:return f"La última lectura de {name} tiene {int(age)} s. Espera una lectura reciente (menos de 15 s) antes de iniciar."
    if r.get('status') not in READY_STATES:return f"{name} informa estado «{STATE_NAMES.get(r.get('status'),r.get('status'))}». Debe estar libre para iniciar."
    return None

def monitor_copy_bytes(path):
    """Bytes de la copia para el Monitor: el mismo 3MF, con printer_model_id completado si Orca CLI lo dejó vacío.

    El CLI no conoce el modelo de la impresora y escribe printer_model_id="" en slice_info.config; Flash Studio
    escribe p. ej. "Flashforge-AD5X" y el Monitor compara ese dato con el modelo que informa la impresora.
    Solo cambia la copia local del Monitor: el archivo enviado a la impresora no se modifica.
    """
    import re
    source=Path(path);buffer=io.BytesIO()
    with zipfile.ZipFile(source) as old:
        names=old.namelist();model=''
        if 'Metadata/project_settings.config' in names:
            try:model=str(json.loads(old.read('Metadata/project_settings.config').decode('utf-8-sig')).get('printer_model') or '').strip()
            except ValueError:model=''
        if not model or 'Metadata/slice_info.config' not in names:return source.read_bytes()
        info_xml=old.read('Metadata/slice_info.config').decode('utf-8')
        filled=re.sub(r'(<metadata key="printer_model_id" value=")(")',lambda m:m[1]+re.sub(r'[^A-Za-z0-9.]+','-',model)+m[2],info_xml)
        if filled==info_xml:return source.read_bytes()
        with zipfile.ZipFile(buffer,'w') as out:
            for item in old.infolist():
                clone=zipfile.ZipInfo(item.filename,item.date_time);clone.compress_type=item.compress_type;clone.external_attr=item.external_attr
                if item.filename=='Metadata/slice_info.config':out.writestr(clone,filled.encode('utf-8'))
                else:
                    with old.open(item) as inp,out.open(clone,'w',force_zip64=item.file_size>0x7fffffff) as dest:
                        while True:
                            chunk=inp.read(1024*1024)
                            if not chunk:break
                            dest.write(chunk)
    return buffer.getvalue()

def retain_for_monitor(b,printer,path,name):
    """Deja una copia del 3MF entregado donde el Monitor busca el archivo activo.

    Las Flashforge no devuelven el G-code por la red: el Monitor lo identifica
    por nombre, modelo y capas en DATA/creator_slicer_cache, con el mismo formato que
    sus propias capturas (<sha256>.3mf + .origin.json con el nombre remoto).
    """
    if printer.get('protocol')!='flashforge' or not getattr(b,'DATA',None):return None
    try:
        folder=Path(b.DATA)/'creator_slicer_cache';folder.mkdir(parents=True,exist_ok=True)
        data=monitor_copy_bytes(path);digest=hashlib.sha256(data).hexdigest()
        target=folder/(digest+'.3mf')
        if not target.exists():
            pending=target.with_suffix('.pending');pending.write_bytes(data);pending.replace(target)
        target.with_suffix('.origin.json').write_text(json.dumps({'name':name}),encoding='utf-8')
        stored=sorted([f for f in folder.iterdir() if f.suffix in ('.3mf','.gcode')],key=lambda f:f.stat().st_mtime);size=sum(f.stat().st_size for f in stored)
        while len(stored)>1 and (size>500_000_000 or len(stored)>32):
            old=stored.pop(0)
            if old==target:continue
            size-=old.stat().st_size;old.unlink();old.with_suffix('.origin.json').unlink(missing_ok=True)
        return str(target)
    except (OSError,ValueError,zipfile.BadZipFile):return None

BUSY_STATES=('printing','paused','pausing','resuming','heating','preparing','busy','starting','cancelling')
def printer_busy(r,now=None):
    import time
    if not isinstance(r,dict) or not r.get('ok') or r.get('status') not in BUSY_STATES:return ''
    ts=r.get('timestamp')
    if not isinstance(ts,(int,float)) or ((time.time() if now is None else now)*1000-ts)>300000:return ''
    if r.get('status') in ('paused','pausing'):return 'La impresora tiene una impresión en pausa. Termínala o cancélala en la impresora antes de enviar otra.'
    return 'La impresora está trabajando. Podrás enviar cuando termine.'

def send_job(engines,b,printer,payload):
    if payload.get('confirmed') is not True:raise ValueError('Revisa impresora, materiales y archivo antes del envío')
    capabilities(printer)
    uid=payload.get('job');start=payload.get('start') is True
    import impresion_opciones
    options=impresion_opciones.clean(payload.get('options'),printer,b.READINGS.get(printer['id'],{})) if start else None
    # 056: no se envía otro trabajo mientras la impresora trabaja (la pausa también cuenta). Solo se mira la última
    # lectura que ya tiene el Monitor; no se pregunta nada nuevo a la impresora.
    busy=printer_busy(b.READINGS.get(printer['id'],{}))
    if busy:raise ValueError(busy)
    with engines.lock:
        if any(other.get('printer')==printer['id'] and other.get('id')!=uid and (other.get('transfer',{}).get('status') in ('sending','verifying') or start and other.get('transfer',{}).get('status') =='start-requested' and other.get('transfer',{}).get('requestedStart')) for other in engines.jobs.values()):raise ValueError('Hay otro envío o inicio sin confirmar para esta impresora. Revisa su estado antes de continuar.')
        job=engines.jobs.get(uid)
        if not job or job['printer']!=printer['id'] or job['model']!=printer.get('model',''):raise ValueError('El laminado no pertenece a esta impresora')
        previous=job.get('transfer',{});retry=payload.get('retryConfirmed') is True
        if previous.get('status') in ('sending','verifying','uploaded','start-requested','started','start-rejected','uncertain'):
            if not (retry and previous.get('status') in ('uncertain','start-rejected')):raise ValueError('Este envío ya se solicitó. Revisa la impresora y autoriza expresamente otro intento antes de repetirlo.')

        kind='output' if printer.get('protocol') in ('bambu','flashforge') else 'gcode';path=engines.artifact(uid,kind)
        expected=job.get('gcodeSha256' if kind=='gcode' else 'outputSha256')
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=expected:raise ValueError('El archivo laminado cambió; vuelve a laminar')
        if start:
            reason=start_readiness(b,printer)
            if reason:raise ValueError(reason)
        delivery_package=None
        if printer.get('protocol')=='flashforge':
            from flashforge_package import prepare
            path,delivery_package=prepare(path)
        extension='.3mf' if kind=='output' else '.gcode';name='Imaquina_'+uid[:12]+('_'+uuid.uuid4().hex[:6] if retry else '')+extension
        if retry:
            job.setdefault('transferAttempts',[]).append(dict(previous));job['transferAttempts']=job['transferAttempts'][-20:]
        job['transfer']=dict(status='sending',progress=0,bytesSent=0,totalBytes=path.stat().st_size,requestedAt=int(time.time()*1000),requestedStart=start,protocol=printer.get('protocol'),package=delivery_package,remote=name,message='Transfiriendo a '+printer.get('name',printer['id']))
        (path.parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
    snapshot=dict(printer)
    def work():
        last=[0.0]
        def report_progress(sent,total):
            now=time.monotonic()
            if sent!=total and now-last[0]<.1:return
            last[0]=now
            with engines.lock:job['transfer'].update(status='verifying' if sent==total else 'sending',bytesSent=sent,totalBytes=total,progress=sent*100/max(1,total),message='Bytes enviados; esperando verificación de la impresora.' if sent==total else 'Enviando archivo por la red local…')
            b.notify()
        PROGRESS.callback=report_progress
        try:
            current=b.printer(snapshot['id'])
            if not current or any(current.get(k)!=snapshot.get(k) for k in ('ip','port','protocol','serial','code','apiKey','model','uploadPort','wsPort','authMode','username','slotCount','flashforgeFamily')):raise ValueError('La conexión cambió antes del envío')
            def check():
                now=b.printer(snapshot['id'])
                if not now or any(now.get(k)!=snapshot.get(k) for k in ('ip','port','protocol','serial','code','apiKey','model','uploadPort','wsPort','authMode','username','slotCount','flashforgeFamily')):raise ValueError('La conexión cambió antes del inicio')
                reason=start_readiness(b,snapshot)
                if reason:raise ValueError(reason)
            requested_at=int(time.time()*1000)
            retain_for_monitor(b,snapshot,path,name)
            report=job.get('report',{})
            result=transfer(snapshot,path,name,start,dict(report,printOptions=options) if options else report,check)
            if options:
                impresion_opciones.keep(b,snapshot['id'],options)
                if options['timelapse'] and not printer_films(snapshot) and result.get('status')=='start-requested':impresion_opciones.request(b,snapshot,job.get('name') or name)
            result.update(protocol=printer.get('protocol'),requestedStart=start,requestedAt=requested_at,progress=100,bytesSent=path.stat().st_size,totalBytes=path.stat().st_size)
        except Exception as e:result=dict(status='uncertain',protocol=printer.get('protocol'),requestedStart=start,requestedAt=job['transfer'].get('requestedAt'),remote=name,progress=job['transfer'].get('progress',0),bytesSent=job['transfer'].get('bytesSent',0),totalBytes=path.stat().st_size,message='No se confirmó el envío: '+str(e)+'. Revisa la impresora; no se reintentará automáticamente.')
        finally:PROGRESS.callback=None
        for key in ('serial','code','apiKey'):
            if snapshot.get(key):result['message']=str(result.get('message','')).replace(str(snapshot[key]),'[oculto]')
        with engines.lock:
            result['package']=job['transfer'].get('package');job['transfer']=result
            (path.parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
        b.notify()
    threading.Thread(target=work,daemon=True).start()
    return dict(ok=True,message='Transferencia iniciada. El estado aparecerá junto al laminado.')


PROTOCOLS=('moonraker','flashforge','creality','bambu','octoprint','prusalink')
def capabilities(printer):
    protocol=printer.get('protocol')
    if protocol=='sdcp':raise ValueError('SDCP se conserva en Monitor; los archivos de resina no se generan con el motor FDM de Orca')
    if protocol=='snapmaker-sacp':raise ValueError('El envío e inicio SACP requieren ampliar el adaptador documentado; Monitor conserva conexión y pausa')
    if protocol not in PROTOCOLS:raise ValueError('El protocolo requiere un adaptador antes de poder enviar o iniciar')
    return dict(upload=True,start=True,physicalValidation=False)

def delivery_result(name,start):
    return dict(status='start-requested' if start else 'uploaded',remote=name,message='Inicio solicitado. Esperando confirmación del estado de la impresora.' if start else 'Archivo transferido. No se solicitó iniciar la impresión.')

def flashforge_mappings(report):
    result=[]
    for slot in report.get('activeSlots',[]):
        i=slot-1;colors=report.get('colors',[]);materials=report.get('materialTypes',[])
        if i>=len(colors) or i>=len(materials):raise ValueError('Falta la asignación del slot T'+str(slot))
        result.append(dict(toolId=i,slotId=slot,materialName=materials[i],toolMaterialColor=colors[i],slotMaterialColor=colors[i]))
    return result

def creality_start(printer,name,report):
    import websocket
    from fleet_transport import ip
    host=ip(printer['ip']);port=int(printer.get('wsPort') or printer.get('port') or 9999)
    if port==80:port=9999
    ws=websocket.create_connection(f'ws://{host}:{port}',timeout=8,http_proxy_host=None)
    try:
        ws.send(json.dumps({'method':'get','params':{'reqGcodeFile':1}}));remote=None;deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            d=json.loads(ws.recv())
            def paths(value):
                if isinstance(value,dict):
                    for k,v in value.items():
                        if k=='path' and isinstance(v,str):yield v
                        elif k=='fileInfo' and isinstance(v,str):
                            for row in v.split(';'):
                                fields=row.split(':')
                                if len(fields)>1:yield fields[0]+'/'+fields[1]
                        else:yield from paths(v)
                elif isinstance(value,list):
                    for v in value:yield from paths(v)
            remote=next((v for v in paths(d) if v.endswith('/'+name) and '..' not in v.split('/')),None)
            if remote:break
        if not remote:raise ValueError('Creality no confirmó la ruta del archivo; no se enviará una ruta inventada')
        if report.get('singleExtruderMultiMaterial') and len(report.get('activeSlots',[]))>1:
            mapping=printer.get('cfsMapping',{})
            rows=[]
            for slot in report['activeSlots']:
                value=mapping.get(str(slot),{})
                if type(value.get('boxId')) is not int or type(value.get('materialId')) is not int:raise ValueError('Falta la correspondencia física CFS para T'+str(slot))
                rows.append(dict(id=str(slot-1),type=report['materialTypes'][slot-1],color=report['colors'][slot-1],boxId=value['boxId'],materialId=value['materialId']))
            ws.send(json.dumps({'method':'set','params':{'colorMatch':{'path':remote,'list':rows}}}))
            params={'multiColorPrint':{'gcode':remote,'enableSelfTest':0}}
        else:params={'opGcodeFile':'printprt:'+remote}
        ws.send(json.dumps({'method':'set','params':params}))
    finally:ws.close()

def bambu_start(printer,path,name,report):
    options=report.get('printOptions') or {}
    from fleet_bambu import session
    with zipfile.ZipFile(path) as z:
        files=[n for n in z.namelist() if n.lower().endswith('.gcode')]
        if len(files)!=1:raise ValueError('Bambu requiere un único G-code de placa en el archivo preparado')
        param=files[0];md5=hashlib.md5(z.read(param)).hexdigest()
    slots=report.get('activeSlots',[1]);count=len(report.get('colors',[])) or max(slots)
    has_ams=int(printer.get('slotCount') or 1)>1
    if not has_ams and slots!=[1]:raise ValueError('Este trabajo requiere AMS o una asignación de una sola bobina')
    mapping=[i if i+1 in slots else -1 for i in range(count)] if has_ams else [-1]*count
    sequence=str(int(time.time()*1000));payload=dict(sequence_id=sequence,command='project_file',param=param,url='ftp://'+name,md5=md5,subtask_name=name,bed_type='auto',timelapse=bool(options.get('timelapse')),bed_leveling=options.get('level',True),flow_cali=bool(options.get('flow')),vibration_cali=False,layer_inspect=False,use_ams=has_ams,ams_mapping=mapping,profile_id='0',project_id='0',subtask_id='0',task_id='0')
    if has_ams:payload['ams_mapping2']=[dict(ams_id=i//4,slot_id=i%4) if i+1 in slots else dict(ams_id=255,slot_id=255) for i in range(count)]
    s=session(printer);s.read()
    info=s.client.publish('device/'+printer['serial']+'/request',json.dumps({'print':payload}),qos=0)
    info.wait_for_publish(timeout=10)
    if not info.is_published():raise ValueError('No se confirmó la transmisión MQTT; revisa la impresora')
    return sequence

def reconcile(engines,b):
    notices={}
    if hasattr(b,'records'):
        for _,kind,row in b.records():
            if kind=='machine-notices':notices[row.get('printer')]=row.get('events',[])
    with engines.lock:
        for job in engines.jobs.values():
            delivery=job.get('transfer',{})
            if delivery.get('status') not in ('start-requested','uncertain') or not delivery.get('requestedStart'):continue
            events=notices.get(job['printer'],[])
            native=next((event for event in events if event.get('active') and event.get('firstSeen',0)>=delivery.get('requestedAt',0) and (not event.get('jobFilename') or str(event['jobFilename']).replace('\\','/').split('/')[-1]==delivery.get('remote')) and str(event.get('code','')).upper() in ('29','E0029')),None)
            if native:
                delivery.update(status='start-rejected',message='La impresora reportó E0029: no pudo descargar o leer el modelo enviado. Comprueba su memoria y la conexión antes de volver a enviar.')
                parent=Path(job.get('gcode') or job.get('output','')).parent
                if parent.is_dir():(parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
                continue
            reading=b.READINGS.get(job['printer'],{})
            if delivery.get('status')=='start-requested' and time.time()*1000-delivery.get('requestedAt',0)>60000 and (not reading.get('ok') or not 0<=time.time()*1000-reading.get('timestamp',0)<15000):
                delivery.update(status='uncertain',message='La solicitud terminó, pero no hay telemetría reciente que confirme el inicio. Revisa la impresora; no se repetirá la orden.')
                parent=Path(job.get('gcode') or job.get('output','')).parent
                if parent.is_dir():(parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
                continue
            if not reading.get('ok') or reading.get('timestamp',0)<delivery.get('requestedAt',0) or not 0<=time.time()*1000-reading.get('timestamp',0)<15000:continue
            if delivery.get('status')=='start-requested' and time.time()*1000-delivery.get('requestedAt',0)>60000 and reading.get('status') in READY_STATES:
                delivery.update(status='uncertain',message='La impresora sigue disponible y no confirmó el inicio durante un minuto. Comprueba su pantalla; no se repetirá la orden automáticamente.')
                parent=Path(job.get('gcode') or job.get('output','')).parent
                if parent.is_dir():(parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
                continue
            filename=str(reading.get('filename','')).replace('\\','/').split('/')[-1]
            if filename and _ff_name(filename).rsplit('.',1)[0]==_ff_name(delivery.get('remote')).rsplit('.',1)[0] and reading.get('status') in ('printing','paused','heating'):
                delivery.update(status='started',message='La impresora confirmó el trabajo enviado en ejecución.')
                parent=Path(job.get('gcode') or job.get('output','')).parent
                if parent.is_dir():(parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')
            elif delivery.get('status')=='start-requested' and time.time()*1000-delivery.get('requestedAt',0)>60000:
                delivery.update(status='uncertain',message='La impresora no confirmó este archivo durante un minuto. Revisa su pantalla; no se repetirá la orden automáticamente.')
                parent=Path(job.get('gcode') or job.get('output','')).parent
                if parent.is_dir():(parent/'resultado.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf8')


def _ff_name(value):
    import urllib.parse
    return urllib.parse.unquote(str(value or '')).replace('\\','/').split('/')[-1].strip().casefold()

def flashforge_confirm(printer,name,size,strict=True):
    """Comprobación de solo lectura en /gcodeList. Nunca repite ni inicia nada.

    strict=True: se exige ver el archivo (antes de un inicio separado con /printGcode, Creator 5 Pro); si no, error.
    strict=False: devuelve {'found', 'names'} (lo que lista la impresora, para diagnóstico) sin bloquear el envío.
    Coincide sin distinguir mayúsculas, rutas ni codificación URL, y también por el nombre sin extensión."""
    from fleet_transport import ip
    base=f'http://{ip(printer["ip"])}:{int(printer.get("uploadPort",8898))}'
    auth=dict(serialNumber=str(printer.get('serial','')),checkCode=str(printer.get('code','')))
    deadline=time.monotonic()+(20 if strict else 8);want=_ff_name(name);stem=want.rsplit('.',1)[0];names=[]
    while True:
        try:result=request(base+'/gcodeList',{'Content-Type':'application/json'},json.dumps(auth).encode())
        except Exception as e:
            if strict:raise
            return dict(found=False,names=names,error=type(e).__name__)
        if result.get('code')!=0:
            if strict:raise ValueError('No se pudo comprobar el archivo en la memoria de Flashforge')
            return dict(found=False,names=names,error='code '+str(result.get('code')))
        rows=result.get('gcodeListDetail') or result.get('gcodeList') or (result.get('result') or {}).get('gcodeList') or []
        names=[]
        for row in rows if isinstance(rows,list) else []:
            filename=row if isinstance(row,str) else (row.get('gcodeFileName') or row.get('fileName') or row.get('name')) if isinstance(row,dict) else None
            got=_ff_name(filename);names.append(str(filename)[:120])
            if got!=want and got.rsplit('.',1)[0]!=stem:continue
            reported=next((row[k] for k in ('fileSize','gcodeFileSize','size') if k in row),None) if isinstance(row,dict) else None
            if strict and reported is not None and int(reported)!=size:raise ValueError('El tamaño recibido por Flashforge no coincide; no se iniciará una copia incompleta')
            return dict(found=True,names=names[:20])
        if time.monotonic()>=deadline:
            if strict:raise ValueError('Flashforge no mostró el archivo en su lista; no se pidió el inicio para no arrancar una copia sin comprobar')
            return dict(found=False,names=names[:20])
        time.sleep(.5)
