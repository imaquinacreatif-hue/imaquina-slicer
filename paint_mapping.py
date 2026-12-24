# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Orca paint tree remapping: preserve subdivisions, change only leaf tool states.
Encoding reference: OrcaSlicer v2.5.3 src/libslic3r/TriangleSelector.cpp serialize/deserialize.
"""
from functools import lru_cache
import re

@lru_cache(maxsize=8192)
def tokens(text):
    if not text:return ()
    try:
        codes=[int(c,16) for c in reversed(text)]
        at=0;pending=1;out=[]
        while pending:
            code=codes[at];at+=1;pending-=1
            if code&3:
                out.append(('split',code));pending+=(code&3)+1
            else:
                value=code>>2
                if value==3:
                    value=codes[at]+3;at+=1
                    if value==18:value=codes[at]+18;at+=1
                if not 0<=value<=32:raise ValueError()
                out.append(('leaf',value))
        if at!=len(codes):raise ValueError()
        return tuple(out)
    except (IndexError,ValueError):raise ValueError('Pintura por cara no válida; no se eliminará al convertir')

@lru_cache(maxsize=8192)
def states(text):return frozenset(value for kind,value in tokens(text) if kind=='leaf' and value)

@lru_cache(maxsize=32768)
def _remap(text,mapping):
    mapping=dict(mapping);out=[]
    for kind,value in tokens(text):
        if kind=='split':out.append(format(value,'X'));continue
        value=mapping.get(value,value) if value else 0
        if not 0<=value<=32:raise ValueError('Slot de pintura fuera de rango')
        if value<3:out.append(format(value<<2,'X'))
        elif value<=17:out.extend(('C',format(value-3,'X')))
        else:out.extend(('C','F',format(value-18,'X')))
    return ''.join(reversed(out))

def remap(text,mapping):return _remap(text,tuple(sorted((int(k),v) for k,v in mapping.items())))

def zones(part,colors):
    attrs=part.get('triangle_attributes',{});counts={}
    for a in (attrs.values() if isinstance(attrs,dict) else attrs):
        for slot in states(a.get('paint_color','')):counts[slot]=counts.get(slot,0)+1
    return [dict(slot=slot,color=colors[slot-1] if slot<=len(colors) and re.fullmatch('#[a-fA-F0-9]{6}',str(colors[slot-1])) else '#808080',facets=count) for slot,count in sorted(counts.items())]
