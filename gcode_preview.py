"""Read actual extrusion paths, layer heights, widths and features from G-code.
Preview data never substitutes another job's geometry or printer spool palette.
"""
import math,re
FEATURES={'outer':('Perímetro externo','#FF9900'),'inner':('Perímetro interno','#FFE13B'),'sparse':('Relleno','#B94339'),'solid':('Relleno sólido','#9646D2'),'top':('Superficie superior','#EC3457'),'bottom':('Superficie inferior','#CF6043'),'bridge':('Puente','#3A87C6'),'support':('Soportes','#54C69B'),'interface':('Interfaz de soportes','#2D956F'),'brim':('Adhesión','#78BFC1'),'purge':('Torre de purga','#A7ADAE'),'custom':('Extrusión personalizada','#ABB5BB')}
def feature(text):
 t=text.lower()
 for words,key in [(('external perimeter','outer wall'),'outer'),(('internal perimeter','inner wall','perimeter'),'inner'),(('top surface','top solid'),'top'),(('bottom surface','bottom solid'),'bottom'),(('internal solid','solid infill'),'solid'),(('sparse','internal infill','infill'),'sparse'),(('bridge',),'bridge'),(('support interface',),'interface'),(('support',),'support'),(('prime tower','wipe tower','purge','flush'),'purge'),(('skirt','brim'),'brim')]:
  if any(w in t for w in words):return key
 return 'custom'
def parse(path,colors,metadata=None,sink=None,progress=None):
 used_set=set();feature_set=set();processed=0;total_bytes=path.stat().st_size
 layers=[];layer=None;world=[0.,0.,0.];offset=[0.,0.,0.];tool=0;extruders={};absolute=True;relative_e=False;width=.42;height=.2;kind='custom';count=0;pause_layers=[];pause_lines=[];pause_events=[];pending_pause=False
 def emit(a,b):
  nonlocal count
  if layer is None:return
  if sink is not False:
   segment=[round(a[0],4),round(a[1],4),round(b[0],4),round(b[1],4),tool,width,kind,height,round(a[2],4),round(b[2],4)]
   if sink is None:layer['segments'].append(segment)
   else:sink.write(segment)
  layer['segmentCount']=layer.get('segmentCount',0)+1;count+=1;feature_set.add(kind)
  if kind!='purge':used_set.add(tool)

 with path.open('r',encoding='utf8',errors='replace') as source:
  for number,line in enumerate(source,1):
   processed+=len(line)
   if progress and number%8192==0:progress(min(99,int(processed*100/max(1,total_bytes))))
   line=line.strip()
   if line.startswith((';LAYER_CHANGE','; CHANGE_LAYER')):
    layer=dict(z=world[2],segments=[],byteOffset=(sink.offset if sink not in (None,False) else 0),segmentCount=0,number=len(layers)+1,startLine=number,insertAfterLine=None,firstExtrusionLine=None);layers.append(layer)
   z_comment=re.match(r';\s*(?:Z|Z_HEIGHT):\s*([-+0-9.eE]+)',line)
   if z_comment and layer is not None:
    try:layer['z']=float(z_comment.group(1))
    except ValueError:pass
   if layer is not None and layer['firstExtrusionLine'] is None and line.startswith(';AFTER_LAYER_CHANGE'):layer['insertAfterLine']=number
   if layer is not None and layer['firstExtrusionLine'] is None and line.startswith('SET_PRINT_STATS_INFO'):
    stats=re.search(r'CURRENT_LAYER=(\d+)',line)
    if stats:layer['firmwareLayer']=int(stats.group(1));layer['insertAfterLine']=number
   if layer is not None and layer['firstExtrusionLine'] is None and line.startswith(';_SET_FAN_SPEED_CHANGING_LAYER') and layer['insertAfterLine'] is not None:layer['insertAfterLine']=number
   role=re.match(r';\s*(?:TYPE|FEATURE):\s*(.*)',line)
   if role:kind=feature(role.group(1))
   shape=re.match(r';\s*(WIDTH|LINE_WIDTH|HEIGHT|LAYER_HEIGHT):\s*([-+0-9.eE]+)',line)
   if shape:
    try:
     v=float(shape.group(2))
     if v>0 and math.isfinite(v):
      if shape.group(1) in ('WIDTH','LINE_WIDTH'):width=v
      else:height=v
    except ValueError:pass
   if 'pause print' in line.lower().replace('_',' ') or 'IMAQUINA_PAUSE_BEGIN' in line:pending_pause=True
   cmd=line.split(';',1)[0].strip()
   if not cmd:continue
   if re.fullmatch(r'T\d+',cmd):tool=int(cmd[1:]);continue
   if cmd in ('M600','M601','M25','PAUSE','M400 U1') and pending_pause and layer is not None:
    pause_layers.append(layer['number']);pause_lines.append(number);pause_events.append(dict(layer=layer['number'],line=number,nozzleZ=world[2],command=cmd));pending_pause=False
   if cmd=='G90':absolute=True
   if cmd=='G91':absolute=False
   if cmd=='M82':relative_e=False
   if cmd=='M83':relative_e=True
   vals={k:float(v) for k,v in re.findall(r'([XYZEFIJR])\s*([-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?)',cmd)}
   if re.match(r'^G92(?:\s|$)',cmd):
    for i,k in enumerate('XYZ'):
     if k in vals:offset[i]=world[i]-vals[k]
    if 'E' in vals:extruders[tool]=vals['E']
    continue
   match=re.match(r'^G([0123])(?:\s|$)',cmd)
   if not match:continue
   move=int(match[1]);end=[(vals[k]+offset[i] if absolute else world[i]+vals[k]) if k in vals else world[i] for i,k in enumerate('XYZ')];old_e=extruders.get(tool,0.);delta_e=(vals['E'] if relative_e else vals['E']-old_e) if 'E' in vals else 0.
   if layer is not None and delta_e>1e-8:
    if layer['firstExtrusionLine'] is None and (math.dist(world[:2],end[:2])>1e-7 or move in (2,3)):layer['firstExtrusionLine']=number
    if move<=1:
     if math.dist(world[:2],end[:2])>1e-7:emit(world,end)
    else:
     cx=world[0]+vals.get('I',0);cy=world[1]+vals.get('J',0)
     if 'R' in vals and 'I' not in vals and 'J' not in vals:
      dx=end[0]-world[0];dy=end[1]-world[1];chord=math.hypot(dx,dy);radius=abs(vals['R'])
      if chord>0 and radius>=chord/2:
       h=math.sqrt(max(0,radius*radius-chord*chord/4));sign=(1 if move==3 else -1)*(1 if vals['R']>=0 else -1);cx=(world[0]+end[0])/2-sign*dy/chord*h;cy=(world[1]+end[1])/2+sign*dx/chord*h
     radius=math.hypot(world[0]-cx,world[1]-cy);a=math.atan2(world[1]-cy,world[0]-cx);b=math.atan2(end[1]-cy,end[0]-cx);sweep=(b-a)%(2*math.pi) if move==3 else -((a-b)%(2*math.pi))
     if abs(sweep)<1e-8 and radius>0:sweep=2*math.pi*(1 if move==3 else -1)
     steps=max(1,math.ceil(abs(sweep)/(.12)),math.ceil(abs(sweep)*radius/.6));last=world
     for j in range(1,steps+1):
      angle=a+sweep*j/steps;point=[cx+radius*math.cos(angle),cy+radius*math.sin(angle),world[2]+(end[2]-world[2])*j/steps] if j<steps else end;emit(last,point);last=point
   world=end
   if 'E' in vals:extruders[tool]=old_e+vals['E'] if relative_e else vals['E']
 used=sorted(used_set);features=sorted(feature_set)
 for l in layers:l['pauseBeforeLine']=(l['insertAfterLine']+1) if l['insertAfterLine'] is not None else l['firstExtrusionLine'] or l['startLine']+1
 for event in pause_events:event.update(z=layers[event['layer']-1]['z'],beforeLayer=event['layer'],afterLayer=event['layer']-1)
 return dict(ok=True,pauseEvents=pause_events,layers=layers,segments=count,truncated=False,colors=colors,usedTools=used,features={k:dict(name=FEATURES[k][0],color=FEATURES[k][1]) for k in features},pauses=sorted(set(pause_layers)),pauseLines=pause_lines,**(metadata or {}))
