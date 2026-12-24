"""Keep support/seam annotations separate from material paint."""
import re
from xml.sax.saxutils import quoteattr

def values(part):
    attrs=part.get('triangle_attributes',{})
    return attrs.values() if isinstance(attrs,dict) else attrs

def has_color(part):
    return any('paint_color' in a for a in values(part))

def validate(part):
    for attrs in values(part):
        for key in attrs:
            local=key.rsplit('}',1)[-1]
            if (key!=local and local=='paint_color') or local in ('pid','p1','p2','p3') or (('color' in local.lower() or 'segmentation' in local.lower()) and local not in ('paint_color','support_segmentation','seam_segmentation')):
                raise ValueError('Propiedad de material por cara no reconocida: '+local)

def serialize(attrs):
    output=[]
    for index,(key,value) in enumerate(attrs.items()):
        if key.startswith('{'):
            uri,local=key[1:].split('}',1);prefix='imq'+str(index)
            output.append(' xmlns:'+prefix+'='+quoteattr(uri));key=prefix+':'+local
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.:-]*',key):raise ValueError('Nombre de propiedad de cara no válido')
        output.append(' '+key+'='+quoteattr(str(value)))
    return ''.join(output)
