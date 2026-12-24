import face_properties
"""Streaming 3MF meshes and compact indexed buffers; no triangle/ZIP size quotas."""
import array,io,json,math,posixpath,re,struct,sys,xml.etree.ElementTree as ET
from collections.abc import Sequence

class Triples(Sequence):
    def __init__(self,values=None,kind='d'):self.values=values if values is not None else array.array(kind)
    def __len__(self):return len(self.values)//3
    def __getitem__(self,index):
        if isinstance(index,slice):return [self[i] for i in range(*index.indices(len(self))) ]
        if index<0:index+=len(self)
        if not 0<=index<len(self):raise IndexError(index)
        return list(self.values[index*3:index*3+3])
    def __iter__(self):
        a=self.values
        for i in range(0,len(a),3):yield [a[i],a[i+1],a[i+2]]

class MappedVertices(Sequence):
    def __init__(self,vertices,matrices):
        if isinstance(vertices,MappedVertices):matrices=vertices.matrices+matrices;vertices=vertices.vertices
        self.vertices=vertices;combined=(1,0,0,0,1,0,0,0,1,0,0,0)
        for m in matrices:
            combined=tuple(sum(combined[j*3+t]*m[t*3+k] for t in range(3)) for j in range(3) for k in range(3))+tuple(sum(combined[9+t]*m[t*3+k] for t in range(3))+m[9+k] for k in range(3))
        self.matrices=[combined];self.matrix=combined
    def __len__(self):return len(self.vertices)
    def apply(self,v):
        m=self.matrix;x,y,z=v
        return [x*m[0]+y*m[3]+z*m[6]+m[9],x*m[1]+y*m[4]+z*m[7]+m[10],x*m[2]+y*m[5]+z*m[8]+m[11]]
    def __getitem__(self,index):
        if isinstance(index,slice):return [self[i] for i in range(*index.indices(len(self)))]
        return self.apply(self.vertices[index])
    def __iter__(self):
        for v in self.vertices:yield self.apply(v)

def coords(vertices):
    """063: los vértices ya colocados como matriz numpy (n×3), con las mismas operaciones y en el mismo orden que
    MappedVertices.apply (mismo resultado, bit a bit). None si no se puede (se recorre como antes)."""
    try:
        import numpy as np
    except ImportError:
        return None
    if isinstance(vertices,MappedVertices) and isinstance(vertices.vertices,Triples) and vertices.vertices.values.typecode=='d':
        a=np.frombuffer(vertices.vertices.values,dtype=np.float64).reshape(-1,3);m=vertices.matrix;X,Y,Z=a[:,0],a[:,1],a[:,2]
        return np.stack([((X*m[0]+Y*m[3])+Z*m[6])+m[9],((X*m[1]+Y*m[4])+Z*m[7])+m[10],((X*m[2]+Y*m[5])+Z*m[8])+m[11]],1)
    if isinstance(vertices,Triples) and vertices.values.typecode=='d':
        return np.frombuffer(vertices.values,dtype=np.float64).reshape(-1,3)
    return None

class SafeXMLStream:
    def __init__(self,source):self.source=source;self.tail=b''
    def read(self,n=-1):
        data=self.source.read(n);test=(self.tail+data).upper()
        if b'<!DOCTYPE' in test or b'<!ENTITY' in test:raise ValueError('XML con entidades no permitido')
        self.tail=test[-16:];return data

KNOWN_PREFIXES={'slic3rpe':'http://schemas.slic3r.org/3mf/2017/06','p':'http://schemas.microsoft.com/3dmanufacturing/production/2015/06','m':'http://schemas.microsoft.com/3dmanufacturing/material/2015/02','BambuStudio':'http://schemas.bambulab.com/package/2021'}

def declare_prefixes(data):
    """054: Orca, Snapmaker Orca, Bambu y Creality leen el XML sin espacios de nombres y aceptan prefijos sin declarar
    (p. ej. <slic3rpe:text> de un texto en relieve en model_settings.config). Se declaran en el elemento raíz para
    poder leerlo; el prefijo se conserva al volver a escribirlo."""
    used=set(re.findall(rb'</?([A-Za-z_][\w.-]*):[A-Za-z_]',data))|set(re.findall(rb'\s([A-Za-z_][\w.-]*):[A-Za-z_][\w.-]*\s*=',data))
    missing=[x.decode() for x in sorted(used) if x not in (b'xml',b'xmlns') and not re.search(rb'xmlns:'+re.escape(x)+rb'\s*=',data)]
    root=re.search(rb'<(?![?!])[^\s/>]+',data)
    if not missing or not root:return data
    extra=''.join(' xmlns:%s="%s"'%(x,KNOWN_PREFIXES.get(x,'urn:imaquina:prefijo:'+x)) for x in missing)
    for x in missing:ET.register_namespace(x,KNOWN_PREFIXES.get(x,'urn:imaquina:prefijo:'+x))
    return data[:root.end()]+extra.encode()+data[root.end():]

def parse_xml(data):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('XML con entidades no permitido')
    try:return ET.fromstring(data)
    except ET.ParseError as error:
        if 'unbound prefix' not in str(error):raise
        return ET.fromstring(declare_prefixes(data))

def parse_model(archive,name,progress=None):
    try:return _parse_model(archive,name,progress)
    except ET.ParseError as error:
        if 'unbound prefix' not in str(error):raise
        data=declare_prefixes(archive.read(posixpath.normpath(name.lstrip('/'))))
        return _parse_model(archive,name,progress,data)

# 063: lectura rápida de mallas. Un 3MF grande (ARA.3mf: 330 MB de XML) tardaba ~30 s leyendo elemento por elemento.
# Los bloques <vertices>/<triangles> se leen con expresiones regulares y numpy; el resto del archivo (objetos, componentes,
# placas) se sigue leyendo con ElementTree. Si algo no tiene la forma habitual (prefijos, entidades, otro orden de
# atributos…) se usa la lectura de siempre: el resultado es el mismo, solo cambia el tiempo.
class _Slow(Exception):pass
_TRI_STRIP=re.compile(rb'<triangle v1="([0-9]+)" v2="([0-9]+)" v3="([0-9]+)"[^<>]*?/>')
_VERT=re.compile(rb'<vertex x="([-+0-9.eE]+)" y="([-+0-9.eE]+)" z="([-+0-9.eE]+)"\s*/>')
_TRI=re.compile(rb'<triangle v1="([0-9]+)" v2="([0-9]+)" v3="([0-9]+)"')
_TRI_REST=re.compile(rb'<triangle v1="[0-9]+" v2="[0-9]+" v3="[0-9]+"([^<>]*?)/>')
_TRI_PAINT=re.compile(rb'<triangle v1="[0-9]+" v2="[0-9]+" v3="[0-9]+"((?: [A-Za-z_][\w.-]*="[^"<>&\t\n\r]*")*)\s*/>')  # atributos sin prefijo
_ATTR=re.compile(rb'\s+([A-Za-z_][\w.-]*)="([^"<>&\t\n\r]*)"')

def _numbers(text,count,kind):
    """Convierte «n n n …» en números con numpy. Si no salen exactamente los esperados, se usa la lectura de siempre."""
    import numpy
    words=text.split()
    if len(words)!=count:raise _Slow
    try:return numpy.array(words).astype(kind) if count else numpy.zeros(0,kind)
    except ValueError:raise _Slow

def _fast_vertices(block):
    n=block.count(b'<vertex')
    text=block.replace(b'<vertex x="',b' ').replace(b'" y="',b' ').replace(b'" z="',b' ').replace(b'"/>',b' ')
    if text.count(b'<') or text.count(b'=') or text.count(b'"'):raise _Slow       # algo que no es «x y z»
    values=_numbers(text,3*n,'float64')
    out=array.array('d');out.frombytes(values.astype('<f8').tobytes())
    if sys.byteorder!='little':out.byteswap()
    return out

def _fast_triangles(block,nverts):
    n=block.count(b'<triangle')
    stripped,found=_TRI_STRIP.subn(rb' \1 \2 \3 ',block)
    if found!=n or stripped.count(b'<') or stripped.count(b'"'):raise _Slow
    idx=_numbers(stripped,3*n,'int64')
    out=array.array('I');attrs={}
    if n:
        if int(idx.max())>=nverts or int(idx.min())<0:raise ValueError('Triángulo 3MF fuera de rango')
        out.frombytes(idx.astype('<u4').tobytes())
        if sys.byteorder!='little':out.byteswap()
    low=block.lower()
    if b'paint' not in low and b'segmentation' not in low and not any(t in block for t in (b'p1=',b'p2=',b'p3=',b'pid=')):
        return out,attrs   # ningún triángulo trae atributos que se usen
    paint=_TRI_PAINT.findall(block)
    if len(paint)==n:   # atributos sin prefijo (Orca, Bambu, Snapmaker): paint_color, paint_supports, face_property…
        for i,g in enumerate(paint):
            if not g:continue
            if g.startswith(b' paint_color="') and g.count(b'"')==2:attrs[i]={'paint_color':g[14:-1].decode()};continue   # lo más común
            got={k.decode():v.decode('utf8') for k,v in _ATTR.findall(g)}
            got={k:v for k,v in got.items() if 'paint' in k.lower() or 'segmentation' in k.lower() or k in ('p1','p2','p3','pid')}
            if got:attrs[i]=got
        return out,attrs
    rests=_TRI_REST.findall(block)
    if len(rests)!=n:raise _Slow
    for i,rest in enumerate(rests):
        if not rest or rest.isspace():continue
        pairs=_ATTR.findall(rest)
        if b':' in rest or _ATTR.sub(b'',rest).strip():raise _Slow
        got={k.decode():v.decode('utf8') for k,v in pairs}
        got={k:v for k,v in got.items() if 'paint' in k.lower() or 'segmentation' in k.lower() or k in ('p1','p2','p3','pid')}
        if got:attrs[i]=got
    return out,attrs

def _mesh_blocks(data):
    """Los bloques <vertices>…</vertices> y <triangles>…</triangles>, buscados sin expresiones regulares (rápido)."""
    found=[];at=0
    while True:
        a=data.find(b'<vertices>',at);b=data.find(b'<triangles>',at)
        if a<0 and b<0:break
        tag=b'vertices' if b<0 or 0<=a<b else b'triangles';start=a if tag==b'vertices' else b
        end=data.find(b'</'+tag+b'>',start)
        if end<0:raise _Slow
        found.append((tag,start,start+len(tag)+2,end,end+len(tag)+3));at=end+len(tag)+3
    return found

def _fast_parse_model(data,name,progress=None):
    if re.search(rb'<!(?:DOCTYPE|ENTITY)',data,re.I):raise ValueError('XML con entidades no permitido')
    blocks=_mesh_blocks(data);pieces=[];at=0
    for k,(tag,start,inner,close,end) in enumerate(blocks):
        pieces+=[data[at:start],b'<%s imq="%d"/>'%(tag,k)];at=end
    skeleton=b''.join(pieces+[data[at:]])
    objects={};build=[];current=None;unit='millimeter'
    for event,e in ET.iterparse(io.BytesIO(skeleton),events=('start','end')):
        tag=e.tag.rsplit('}',1)[-1]
        if event=='start':
            if tag=='model':unit=e.get('unit','millimeter')
            if tag=='object':current=dict(id=e.get('id'),name=e.get('name'),vertices=Triples(),triangles=Triples(kind='I'),triangle_attributes={},components=[])
            continue
        if tag in ('vertex','triangle'):raise _Slow   # fuera de un bloque reconocido
        if tag in ('vertices','triangles') and e.get('imq') is not None:
            _,start,inner,close,end=blocks[int(e.get('imq'))]
            if current is not None:
                block=data[inner:close]
                if b'<!--' in block or b'<![CDATA[' in block:raise _Slow
                if tag=='vertices':
                    if len(current['vertices']):raise _Slow
                    current['vertices'].values.extend(_fast_vertices(block))
                else:
                    if len(current['triangles']):raise _Slow
                    values,attrs=_fast_triangles(block,len(current['vertices']))
                    current['triangles'].values.extend(values);current['triangle_attributes'].update(attrs)
            if progress:progress('mesh','Leyendo '+name,end)
        elif tag=='component' and current is not None:current['components'].append(dict(e.attrib))
        elif tag=='object' and current is not None:
            if current['id'] in objects:raise ValueError('Identificador de objeto 3MF duplicado')
            objects[current['id']]=current;current=None
        elif tag=='item':build.append(dict(e.attrib))
        e.clear()
    factor={'micron':.001,'millimeter':1,'centimeter':10,'inch':25.4,'foot':304.8,'meter':1000}.get(unit)
    if factor is None:raise ValueError('Unidad 3MF no compatible')
    return objects,build,factor

def _parse_model(archive,name,progress=None,data=None):
    name=posixpath.normpath(name.lstrip('/'))
    if name.startswith('../') or name not in archive.namelist():raise ValueError('Referencia externa 3MF no disponible')
    if data is None:data=archive.read(name)
    try:return _fast_parse_model(data,name,progress)
    except _Slow:pass
    objects={};build=[];current=None;unit='millimeter';done=0
    with (io.BytesIO(data) if data is not None else archive.open(name)) as stream:
        for event,e in ET.iterparse(SafeXMLStream(stream),events=('start','end')):
            tag=e.tag.rsplit('}',1)[-1]
            if event=='start':
                if tag=='model':unit=e.get('unit','millimeter')
                if tag=='object':current=dict(id=e.get('id'),name=e.get('name'),vertices=Triples(),triangles=Triples(kind='I'),triangle_attributes={},components=[])
                continue
            if tag=='vertex' and current is not None:current['vertices'].values.extend(float(e.get(k,'0')) for k in ('x','y','z'));done+=1
            elif tag=='triangle' and current is not None:
                tri=[int(e.get(k)) for k in ('v1','v2','v3')]
                if min(tri)<0 or max(tri)>=len(current['vertices']):raise ValueError('Triángulo 3MF fuera de rango')
                at=len(current['triangles']);current['triangles'].values.extend(tri)
                attrs={k:v for k,v in e.attrib.items() if 'paint' in k.lower() or 'segmentation' in k.lower() or k in ('p1','p2','p3','pid')}
                if attrs:current['triangle_attributes'][at]=attrs
                done+=1
            elif tag=='component' and current is not None:current['components'].append(dict(e.attrib))
            elif tag=='object' and current is not None:
                if current['id'] in objects:raise ValueError('Identificador de objeto 3MF duplicado')
                objects[current['id']]=current;current=None
            elif tag=='item':build.append(dict(e.attrib))
            if done and done%65536==0 and progress:progress('mesh','Leyendo '+name,stream.tell())
            e.clear()
    factor={'micron':.001,'millimeter':1,'centimeter':10,'inch':25.4,'foot':304.8,'meter':1000}.get(unit)
    if factor is None:raise ValueError('Unidad 3MF no compatible')
    return objects,build,factor

def leaf_paint_slot(text):
    if not text:return 0
    try:
        code=int(text[-1],16)
        if code&3:return 0 # Subdivided faces retain their original encoding for the slicer.
        if code&12==12:
            value=int(text[-2],16)
            return int(text[-3],16)+18 if value==15 else value+3
        return code>>2
    except (ValueError,IndexError):return 0

def write_scene(data,path,progress=None):
    meta={k:data[k] for k in ('bounds','dimensions','sourceModel','colors','materials','painted')};meta['plates']=data.get('plates',[]);meta['sourceSha256']=data.get('sourceSha256');meta['parts']=[];offset=0
    # 057: mezclas de colores del proyecto (Snapmaker Orca), para que la vista completa las muestre igual que el resumen.
    import mezclas
    meta['mixes']=mezclas.parse((data.get('settings') or {}).get('mixed_filament_definitions'));meta['mixGradientMode']=str((data.get('settings') or {}).get('mixed_filament_gradient_mode') or '0')
    from project_model import TWEAK_KEYS as TWEAKS  # 064: qué cambia cada modificador (lista de objetos)
    for p in data['parts']:
        nv=len(p['vertices']);ni=len(p['triangles'])*3
        has_paint=face_properties.has_color(p);paint_offset=offset+nv*12+ni*4 if has_paint else None
        meta['parts'].append(dict(bounds=p.get('bounds'),id=p['id'],name=p['name'],slot=p['slot'],color=p['color'],role=p.get('role','normal_part'),group=p.get('group','root'),plate=p.get('plate','1'),instanceKey=p.get('instanceKey'),**({'tweaks':{k:v for k,v in p['settings'].items() if k in TWEAKS}} if p.get('role','normal_part')!='normal_part' and p.get('settings') else {}),paintZones=p.get('paintZones',[]),vertexCount=nv,indexCount=ni,positionOffset=offset,indexOffset=offset+nv*12,facets=ni//3,paintOffset=paint_offset));offset+=nv*12+ni*4+(ni//3 if has_paint else 0);offset+=(-offset)%4
    header=json.dumps(meta,ensure_ascii=False,separators=(',',':')).encode('utf8');header+=b' '*((-len(header))%4)
    with open(path,'wb') as out:
        out.write(struct.pack('<I',len(header)));out.write(header)
        for part in data['parts']:
            fast=coords(part['vertices'])
            if fast is not None:      # 063: sin recorrer vértice a vértice (mismo float32 que array('f'))
                out.write(fast.astype('<f4').tobytes())
            chunk=array.array('f')
            for v in (part['vertices'] if fast is None else ()):
                chunk.extend(v)
                if len(chunk)>=196608:
                    if sys.byteorder!='little':chunk.byteswap()
                    out.write(chunk.tobytes());chunk=array.array('f')
            if chunk:
                if sys.byteorder!='little':chunk.byteswap()
                out.write(chunk.tobytes())
            source=part['triangles']
            if isinstance(source,Triples) and sys.byteorder=='little':out.write(source.values.tobytes())
            else:
                chunk=array.array('I')
                for tri in source:
                    chunk.extend(tri)
                    if len(chunk)>=196608:
                        if sys.byteorder!='little':chunk.byteswap()
                        out.write(chunk.tobytes());chunk=array.array('I')
                if chunk:
                    if sys.byteorder!='little':chunk.byteswap()
                    out.write(chunk.tobytes())
            attrs=part.get('triangle_attributes',{})
            if face_properties.has_color(part):
                paint=bytearray(len(part['triangles']))
                for i in range(len(paint)):
                    a=attrs.get(i,{}) if isinstance(attrs,dict) else attrs[i]
                    paint[i]=min(255,leaf_paint_slot(a.get('paint_color','')))
                out.write(paint)
            pad=(-out.tell())%4
            if pad:out.write(b'\0'*pad)
            if progress:progress('scene','Preparando vista 3D completa',out.tell())
    return meta
