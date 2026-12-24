"""Validate and normalize the delivery ZIP without altering any member's contents.
Firmware receives classic ZIP headers (no unnecessary ZIP64 or data descriptors).
The original sliced artifact is immutable. A physical E0029 still needs diagnosis.
"""
import hashlib,json,os,shutil,zipfile
from pathlib import Path

def prepare(source):
    source=Path(source);target=source.with_name('flashforge_transfer.3mf');receipt=target.with_suffix('.json')
    with source.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if target.is_file() and receipt.is_file():
        saved=json.loads(receipt.read_text())
        with target.open('rb') as stream:valid=hashlib.file_digest(stream,'sha256').hexdigest()==saved.get('transferSha256')
        if saved.get('sourceSha256')==digest and valid:return target,saved
    pending=target.with_suffix('.pending');members=[]
    try:
        with zipfile.ZipFile(source) as old:
            names=old.namelist()
            if len(set(names))!=len(names):raise ValueError('3MF laminado con entradas duplicadas')
            gcodes=[n for n in names if n.lower().endswith('.gcode')]
            if len(gcodes)!=1:raise ValueError('Flashforge requiere una sola placa laminada')
            gcode=gcodes[0]
            with old.open(gcode) as stream:gcode_md5=hashlib.file_digest(stream,'md5').hexdigest()
            if gcode+'.md5' in names and old.read(gcode+'.md5').decode('ascii').strip().lower()!=gcode_md5:raise ValueError('El MD5 del G-code no coincide con el 3MF; vuelve a laminar')
            with zipfile.ZipFile(pending,'w',allowZip64=False) as out:
                for info in old.infolist():
                    if info.flag_bits&1 or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):raise ValueError('Compresión 3MF no compatible para entrega Flashforge')
                    name=info.filename
                    if name.startswith('/') or '..' in name.replace('\\','/').split('/'):raise ValueError('Ruta no válida en 3MF')
                    clone=zipfile.ZipInfo(name,info.date_time);clone.compress_type=info.compress_type;clone.file_size=info.file_size;clone.external_attr=info.external_attr
                    with old.open(info) as inp,out.open(clone,'w',force_zip64=False) as dest:shutil.copyfileobj(inp,dest,1024*1024)
                    members.append(dict(name=name,bytes=info.file_size,crc32=info.CRC))
        with zipfile.ZipFile(pending) as check:
            bad=check.testzip()
            if bad:raise ValueError('Error CRC al preparar '+bad)
            if any(i.extra or i.flag_bits&8 for i in check.infolist()):raise ValueError('No se pudo normalizar el contenedor de entrega')
        os.replace(pending,target)
        with target.open('rb') as stream:transfer_sha=hashlib.file_digest(stream,'sha256').hexdigest()
        saved=dict(sourceSha256=digest,transferSha256=transfer_sha,sourceBytes=source.stat().st_size,transferBytes=target.stat().st_size,gcodeMd5=gcode_md5,members=members,format='classic-zip-preserved-members',physicalValidation=False)
        receipt.write_text(json.dumps(saved,indent=2));return target,saved
    except Exception:
        pending.unlink(missing_ok=True);raise
