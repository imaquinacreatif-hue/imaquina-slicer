# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Shared, source-preserving object transforms in physical bed coordinates.

Modelo de datos único (el mismo que usa web/transform_core.js):
  edits[clave] = {position:[x,y,z] mm, rotation:[rx,ry,rz] grados (Rz·Ry·Rx), scale:[sx,sy,sz] locales, deleted:bool}
  copies = [{id:'c1', source:clave_original, plate:'1'}] -> instancia con clave 'clave_original~c1'.
Una copia comparte malla, pintura por caras, negativos/modificadores y slots con su original
(como las instancias de OrcaSlicer); solo tiene transformación propia.
"""
import math,re,face_properties
from mesh_io import MappedVertices

COPY_SEPARATOR='~'
COPY_ID=re.compile(r'^c[0-9]{1,6}$')

# Misma clave que el visor (objectKey en web/app.js sobre la escena de mesh_io, que da group='root' por defecto):
# un STL/OBJ sin grupo es el objeto 'root' (028: antes aquí era su id y mover un STL suelto no se podía laminar).
def key(part):return str(part.get('instanceKey') or part.get('group','root') or part['id'])
def bounds(parts):
    result=[[math.inf]*3,[-math.inf]*3]
    for p in parts:
        if p.get('role','normal_part')!='normal_part':continue
        for v in p['vertices']:
            for i in range(3):result[0][i]=min(result[0][i],v[i]);result[1][i]=max(result[1][i],v[i])
    if not all(math.isfinite(v) for a in result for v in a):raise ValueError('La placa no contiene objetos imprimibles')
    return result

def validate_copies(copies,known_keys):
    """Devuelve {clave_copia: clave_origen}. Rechaza ids inválidos, duplicados u orígenes desconocidos."""
    if copies is None:return {}
    if not isinstance(copies,list) or len(copies)>2000:raise ValueError('Lista de copias no válida')
    result={}
    for c in copies:
        if not isinstance(c,dict) or not isinstance(c.get('id'),str) or not COPY_ID.match(c['id']) or not isinstance(c.get('source'),str):raise ValueError('Copia de objeto no válida')
        if c['source'] not in known_keys:raise ValueError('La copia no pertenece a un objeto del proyecto')
        copy_key=c['source']+COPY_SEPARATOR+c['id']
        if copy_key in result:raise ValueError('Copia de objeto duplicada')
        result[copy_key]=c['source']
    return result

def copy_part(part,copy_key,copy_id):
    """Copia ligera: misma malla, triángulos y atributos (pintura); ids y grupos propios."""
    result=dict(part,id=part['id']+COPY_SEPARATOR+copy_id,copyOf=part['id'],instanceKey=copy_key)
    # El grupo identifica el contenedor de negativos/modificadores; la copia tiene el suyo.
    result['group']=part['group']+COPY_SEPARATOR+copy_id if part.get('group') else copy_key
    return result

def part_offsets(value,part_ids):
    """027: {id_parte: [dx,dy,dz]} mm en ejes del objeto (antes de su giro/escala). Valida ids y números."""
    if not value:return {}
    if not isinstance(value,dict) or len(value)>5000:raise ValueError('Desplazamientos de partes no válidos')
    result={}
    for pid,v in value.items():
        if pid not in part_ids:raise ValueError('La parte desplazada no pertenece al proyecto')
        if not isinstance(v,list) or len(v)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>10000 for x in v):raise ValueError('Desplazamiento de parte no válido')
        if any(v):result[pid]=[float(x) for x in v]
    return result

def place(data,bed,edits=None,copies=None,offsets=None):
    edits=edits or {};offsets=offsets or {}
    if not isinstance(edits,dict):raise ValueError('Transformaciones de objetos no válidas')
    groups={}
    for p in data['parts']:groups.setdefault(key(p),[]).append(p)
    copy_sources=validate_copies(copies,set(groups)) if copies else {}
    unknown=set(edits)-set(groups)-set(copy_sources)
    # Edits for other plates belong to the same source; the workflow filters them.
    if unknown:raise ValueError('La transformación no pertenece a un objeto de esta placa')
    lo,hi=data['bounds'];offset=[bed[0]/2-(lo[0]+hi[0])/2,bed[1]/2-(lo[1]+hi[1])/2,-lo[2]];parts=[]
    instances=[(uid,uid,rows) for uid,rows in groups.items()]
    for copy_key,source in copy_sources.items():
        copy_id=copy_key.rsplit(COPY_SEPARATOR,1)[1]
        instances.append((copy_key,source,[copy_part(p,copy_key,copy_id) for p in groups[source]]))
    for uid,source,rows in instances:
        edit=edits.get(uid,{})
        if not isinstance(edit,dict):raise ValueError('Transformación de objeto no válida')
        if edit.get('deleted') is True:continue
        # La base (anclaje) de una copia es la de su original: misma malla en coordenadas de origen.
        a,b=bounds(groups[source]);anchor=[(a[0]+b[0])/2,(a[1]+b[1])/2,a[2]];base=[anchor[i]+offset[i] for i in range(3)]
        position=edit.get('position',base);scale=edit.get('scale',[1,1,1]);rotation=edit.get('rotation',[0,0,0])
        for value,positive in [(position,False),(scale,True),(rotation,False)]:
            if not isinstance(value,list) or len(value)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) or (positive and v<=0) for v in value):raise ValueError('XYZ y escala deben ser números finitos; la escala debe ser positiva')
        matrix=transform_matrix(anchor,position,scale,rotation)
        for part in rows:
            # Las copias comparten el desplazamiento de las partes de su original (como las instancias de Orca).
            off=offsets.get(part.get('copyOf') or part['id'])
            chain=[(1,0,0,0,1,0,0,0,1,off[0],off[1],off[2]),matrix] if off else [matrix]
            parts.append(dict(part,vertices=MappedVertices(part['vertices'],chain)))
    extent=bounds(parts);dimensions=[extent[1][i]-extent[0][i] for i in range(3)]
    return dict(data,parts=parts,bounds=extent,dimensions=dimensions,painted=any(face_properties.has_color(p) for p in parts if p.get('role','normal_part')=='normal_part'),preservePlacement=True,sourcePauses=[z+offset[2] for z in data.get('sourcePauses',[])])


def inherit_assignments(parts,mapping,paint_mapping):
    """Las copias heredan el slot y las zonas de color de su pieza original (definición expresa)."""
    mapping=dict(mapping or {})
    paint=dict(paint_mapping) if isinstance(paint_mapping,dict) else paint_mapping
    for p in parts:
        source=p.get('copyOf')
        if not source:continue
        if source in mapping and p['id'] not in mapping:mapping[p['id']]=mapping[source]
        if isinstance(paint,dict) and source in paint and p['id'] not in paint:paint[p['id']]=paint[source]
    return mapping,paint


def transform_matrix(anchor,position,scale,rotation):
    """Column-vector Rz Ry Rx; serialized using 3MF row-vector convention."""
    x,y,z=map(math.radians,rotation);cx,sx=math.cos(x),math.sin(x);cy,sy=math.cos(y),math.sin(y);cz,sz=math.cos(z),math.sin(z)
    rows=((cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx),(sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx),(-sy,cy*sx,cy*cx))
    linear=[rows[k][j]*scale[j] for j in range(3) for k in range(3)]
    return (*linear,*[position[k]-sum(anchor[j]*linear[j*3+k] for j in range(3)) for k in range(3)])
