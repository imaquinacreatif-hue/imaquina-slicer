"""Read-only physical filament palettes. File colours are never called live spools."""
import math,re,time

def rgb(value,rgba=False):
    if type(value) is int and 0<=value<=0xffffffff:return '#'+format((value>>8) if rgba else value&0xffffff,'06X')[-6:]
    s=str(value or '').strip().lstrip('#')
    if re.fullmatch('[0-9a-fA-F]{8}',s):s=s[:6] if rgba else s[-6:]
    return '#'+s.upper() if re.fullmatch('[0-9a-fA-F]{6}',s) else None

def clean(value):
    s=str(value or '').strip();return '' if s.upper() in ('NONE','UNKNOWN','NA') else s[:30]

def u1_palette(status):
    cfg=status.get('print_task_config',{});detect=status.get('filament_detect',{});rows=detect.get('info',[]);result=[]
    def at(key,i,default=None):
        values=cfg.get(key,[]);return values[i] if isinstance(values,list) and i<len(values) else default
    for i in range(4):
        r=rows[i] if isinstance(rows,list) and i<len(rows) and isinstance(rows[i],dict) else {}
        raw_present=at('filament_exist',i,None)
        present=bool(raw_present) if type(raw_present) in (bool,int) and raw_present in (0,1) else None
        material=at('filament_type',i) or r.get('MAIN_TYPE') or ''
        configured=str(material).upper() not in ('NONE','UNKNOWN','')
        color=rgb(at('filament_color_rgba',i),True) or rgb(r.get('RGB_1'))
        state='empty' if present is False else 'unconfigured' if not configured else 'configured' if color else 'unknown'
        usable=configured and color is not None and present is not False
        if not cfg and not rows:continue
        result.append(dict(slot=i+1,color=color if usable else None,material=str(material) if configured and present is not False else '',vendor=(at('filament_vendor',i) or r.get('VENDOR') or '') if usable else '',spoolId=r.get('CARD_UID') if usable else None,nominalGrams=r.get('WEIGHT') if usable else None,sku=at('filament_sku',i) if usable else None,present=present,selectable=usable,state=state,source='snapmaker-native',subType=clean(at('filament_sub_type',i) or r.get('SUB_TYPE')) if usable else ''))
    return result

def read(b,p):
    if p.get('protocol')=='moonraker' and re.sub('[^a-z0-9]','',str(p.get('model','')).lower()) in ('u1','snapmakeru1'):
        try:
            from moonraker_transport import endpoint
            data=b.http_json(endpoint(p)+'/printer/objects/query?print_task_config&filament_detect',p.get('apiKey',''))
            slots=u1_palette(data.get('result',{}).get('status',{}))
            if slots:return dict(ok=True,available=True,slots=slots,source='Snapmaker U1 · datos actuales de la impresora',timestamp=int(time.time()*1000))
        except (ValueError,OSError,KeyError):pass
    reading=b.READINGS.get(p['id'],{})
    if not reading.get('ok') or not 0<=time.time()*1000-reading.get('timestamp',0)<15000:return dict(ok=True,available=False,slots=[],message='No hay una lectura reciente de los materiales de esta impresora')
    slots=[]
    for row in reading.get('slots',[]):
        if not isinstance(row,dict) or type(row.get('slot')) is not int or not 1<=row['slot']<=32 or row.get('source') in ('gcode-metadata','file','cache'):continue
        color=rgb(row.get('color'));material=str(row.get('material') or '')
        if color or material:slots.append(dict(row,color=color,material=material))
    return dict(ok=True,available=bool(slots),slots=slots,source='Telemetría actual de '+str(p.get('name','impresora')),timestamp=reading.get('timestamp'),message='' if slots else 'El firmware no está reportando colores o materiales físicos; se conservan los del proyecto')

def install_live_palette(b,engines):
    """Add fresh U1 physical slots to the existing Monitor read result, without delaying it."""
    import threading
    stop=threading.Event();engines.palette_stop=stop;engines.palettes={}
    original=b.moon_sync
    def enhanced(p):
        result=original(p)
        with engines.lock:palette=engines.palettes.get(p['id'],{})
        if palette.get('available') and 0<=time.time()*1000-palette.get('timestamp',0)<15000:
            result['slots']=palette['slots'];result['materialStatus']='live-native-palette'
        return result
    b.moon_sync=enhanced
    def poll():
        while not stop.is_set():
            for p in b.printers():
                if stop.is_set():break
                try:
                    palette=read(b,p)
                    with engines.lock:engines.palettes[p['id']]=palette
                except Exception:pass
            stop.wait(10)
    threading.Thread(target=poll,name='Imaquina-physical-spools',daemon=True).start()
