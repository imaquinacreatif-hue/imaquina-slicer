"""Embed the plate preview that Orca rendered into the G-code sent to the printer.

Orca's command line renders Metadata/plate_N.png inside the sliced 3MF but writes the
G-code without "; thumbnail begin" blocks, so printers show their default image. The sizes
and format come from the G-code's own config ("; thumbnails = 48x48/PNG, 300x300/PNG"),
which is what the printer profile asks for. Nothing is added when the profile asks for none,
and a G-code that already carries thumbnails is left as it is.
"""
import base64,io,os,re,zipfile
from pathlib import Path

TAGS={'PNG':'thumbnail','JPG':'thumbnail_JPG','QOI':'thumbnail_QOI'}

def requested(path):
    """Return [(width,height,format)] from the config block at the end of the G-code."""
    size=path.stat().st_size
    with path.open('rb') as f:
        f.seek(max(0,size-1_500_000));tail=f.read().decode('utf8','replace')
    spec=re.findall(r'^; thumbnails = (.*)$',tail,re.M);default=re.findall(r'^; thumbnails_format = (\w+)',tail,re.M)
    default=(default[-1] if default else 'PNG').upper()
    out=[]
    for item in (spec[-1].split(',') if spec else []):
        m=re.fullmatch(r'\s*(\d+)x(\d+)(?:/(\w+))?\s*',item)
        if m:
            w,h=int(m[1]),int(m[2]);fmt=(m[3] or default).upper()
            if 0<w<=1024 and 0<h<=1024:out.append((w,h,fmt))
    return out

def has_thumbnails(path):
    with path.open('rb') as f:head=f.read(4_000_000)
    return re.search(rb'^; thumbnail(?:_\w+)? begin',head,re.M) is not None

def fit(image,w,h):
    from PIL import Image
    image=image.convert('RGBA');box=image.getchannel('A').getbbox()
    if box:
        pad=round(max(box[2]-box[0],box[3]-box[1])*.04)
        box=(max(0,box[0]-pad),max(0,box[1]-pad),min(image.width,box[2]+pad),min(image.height,box[3]+pad));image=image.crop(box)
    scale=min(w/image.width,h/image.height);size=(max(1,round(image.width*scale)),max(1,round(image.height*scale)))
    image=image.convert('RGBa').resize(size,Image.Resampling.LANCZOS).convert('RGBA')
    canvas=Image.new('RGBA',(w,h),(0,0,0,0));canvas.paste(image,((w-size[0])//2,(h-size[1])//2));return canvas

def encode(image,fmt):
    out=io.BytesIO()
    if fmt=='JPG':
        from PIL import Image
        flat=Image.new('RGB',image.size,(255,255,255));flat.paste(image,mask=image.getchannel('A'));flat.save(out,'JPEG',quality=90)
    elif fmt=='QOI':image.save(out,'QOI')
    else:image.save(out,'PNG',optimize=True)
    return out.getvalue()

def block(images):
    text=['; THUMBNAIL_BLOCK_START\n']
    for w,h,fmt,data in images:
        encoded=base64.b64encode(data).decode('ascii');tag=TAGS[fmt]
        text.append(';\n; %s begin %dx%d %d\n'%(tag,w,h,len(encoded)))
        text.extend('; '+encoded[i:i+78]+'\n' for i in range(0,len(encoded),78))
        text.append('; %s end\n;\n'%tag)
    text.append('; THUMBNAIL_BLOCK_END\n\n');return ''.join(text)

def embed(gcode,archive):
    """Insert thumbnails in place. Returns a short report; raises on unreadable inputs."""
    from PIL import Image
    gcode=Path(gcode);sizes=requested(gcode)
    if not sizes:return dict(ok=True,embedded=[],reason='El perfil de la impresora no pide miniaturas')
    if has_thumbnails(gcode):return dict(ok=True,embedded=[],reason='El G-code ya trae miniaturas')
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();codes=[n for n in names if n.lower().endswith('.gcode')]
        stem=codes[0][:-6] if len(codes)==1 else 'Metadata/plate_1'
        source=next((n for n in (stem+'.png','Metadata/plate_1.png') if n in names),None)
        if not source:raise ValueError('El motor no generó la vista de la placa')
        image=Image.open(io.BytesIO(z.read(source)));image.load()
    if not image.convert('RGBA').getchannel('A').getbbox():raise ValueError('La vista de la placa está vacía')
    images=[];skipped=[]
    for w,h,fmt in sizes:
        if fmt not in TAGS:skipped.append('%dx%d/%s'%(w,h,fmt));continue
        try:images.append((w,h,fmt,encode(fit(image,w,h),fmt)))
        except (OSError,KeyError,ValueError):skipped.append('%dx%d/%s'%(w,h,fmt))
    if not images:return dict(ok=False,embedded=[],skipped=skipped,reason='Formato de miniatura no compatible')
    data=block(images).encode('ascii');pending=gcode.with_name(gcode.name+'.thumbs.pending')
    with gcode.open('rb') as src,pending.open('wb') as dst:
        head=src.read(65536);marker=head.find(b'; HEADER_BLOCK_END')
        if marker<0:dst.write(data);dst.write(head)
        else:
            end=head.find(b'\n',marker);end=len(head) if end<0 else end+1
            dst.write(head[:end]);dst.write(b'\n'+data);dst.write(head[end:])
        while chunk:=src.read(1<<20):dst.write(chunk)
    os.replace(pending,gcode)
    return dict(ok=True,embedded=['%dx%d/%s'%(w,h,f) for w,h,f,_ in images],skipped=skipped,source=source)

def extract(path):
    """Decode embedded thumbnails (for tests and diagnostics): [(width,height,tag,bytes)]."""
    text=Path(path).read_text(encoding='utf8',errors='replace')
    return [(int(m[2]),int(m[3]),m[1],base64.b64decode(''.join(l[2:] for l in m[5].splitlines()))) for m in re.finditer(r'^; (thumbnail(?:_\w+)?) begin (\d+)x(\d+) (\d+)\n(.*?)\n; \1 end',text,re.M|re.S)]
