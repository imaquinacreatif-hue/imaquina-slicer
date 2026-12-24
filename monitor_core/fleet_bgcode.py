"""Bounded reader for the public Prusa BGCode v1 block format.
Independent format decoder: CRC32, Deflate, Heatshrink 11/4 and 12/4,
ASCII and MeatPack token streams. No toolpath execution or rewriting.
"""
import re,struct,zlib
LIMIT=__import__('gcode_limits').MAX_GCODE_BYTES

def heatshrink(data,expected,window):
 out=bytearray();bit=0;bits=len(data)*8
 def take(n):
  nonlocal bit
  if bit+n>bits:raise ValueError('Heatshrink truncado')
  result=0
  for _ in range(n):result=(result<<1)|((data[bit//8]>>(7-bit%8))&1);bit+=1
  return result
 while len(out)<expected:
  if take(1):out.append(take(8))
  else:
   distance=take(window)+1;length=take(4)+1
   if len(out)+length>expected:raise ValueError('Heatshrink excede el tamaño declarado')
   for _ in range(length):out.append(out[-distance] if distance<=len(out) else 0)
 return bytes(out)

def meatpack(data):
 out=bytearray();enabled=False;no_spaces=False;i=0
 def byte():
  nonlocal i
  if i>=len(data):raise ValueError('MeatPack truncado')
  v=data[i];i+=1;return v
 while i<len(data):
  if data[i:i+2]==b'\xff\xff':
   i+=2;command=byte()
   if command==251:enabled=True
   elif command in (250,249):enabled=False
   elif command==247:no_spaces=True
   elif command==246:no_spaces=False
   elif command!=248:raise ValueError('Comando MeatPack no compatible')
   continue
  value=byte()
  if not enabled:out.append(value);continue
  table=b'0123456789.'+(b'E' if no_spaces else b' ')+b'\nGX'
  lo=value&15;hi=value>>4
  first=byte() if lo==15 else table[lo];out.append(first)
  if first!=10:out.append(byte() if hi==15 else table[hi])
  if len(out)>LIMIT:raise ValueError('MeatPack supera el límite de expansión')
 # Token whitespace restoration only; coordinates, extrusion and order stay exact.
 lines=[]
 for line in out.decode('utf-8').splitlines(keepends=True):
  if re.match(r'^G\d',line):
   code,sep,comment=line.partition(';');code=re.sub(r'(?<=[0-9.])(?=[XYZEFIJRSPWHCAG])',' ',code);line=code+sep+comment
  lines.append(line)
 return ''.join(lines).encode('utf-8')

def decode(data):
 if len(data)<10 or data[:4]!=b'GCDE':raise ValueError('Cabecera BGCode no válida')
 version,check=struct.unpack_from('<IH',data,4)
 if version!=1 or check not in (0,1):raise ValueError('Versión o verificación BGCode no compatible')
 pos=10;parts=[];total=0;gcode=False
 while pos<len(data):
  start=pos
  if pos+8>len(data):raise ValueError('Bloque BGCode truncado')
  kind,compression,uncompressed=struct.unpack_from('<HHI',data,pos);pos+=8
  if kind not in range(6) or compression not in range(4) or uncompressed>LIMIT:raise ValueError('Tipo o tamaño BGCode no compatible')
  packed=uncompressed
  if compression:
   if pos+4>len(data):raise ValueError('Bloque BGCode truncado')
   packed=struct.unpack_from('<I',data,pos)[0];pos+=4
  parameters=6 if kind==5 else 2
  if packed>LIMIT or pos+parameters+packed+(4 if check else 0)>len(data):raise ValueError('Longitud BGCode no válida')
  params=data[pos:pos+parameters];pos+=parameters;payload=data[pos:pos+packed];pos+=packed
  if check:
   crc=struct.unpack_from('<I',data,pos)[0]
   if zlib.crc32(data[start:pos])&0xffffffff!=crc:raise ValueError('Falló CRC32 del archivo BGCode')
   pos+=4
  if compression==1:
   obj=zlib.decompressobj();raw=obj.decompress(payload,uncompressed+1)
   if len(raw)!=uncompressed or obj.unconsumed_tail or not obj.eof:raise ValueError('Deflate BGCode no válido')
  elif compression in (2,3):raw=heatshrink(payload,uncompressed,11 if compression==2 else 12)
  else:raw=payload
  if len(raw)!=uncompressed:raise ValueError('Tamaño descomprimido BGCode no válido')
  if kind==5:continue
  encoding=struct.unpack('<H',params)[0]
  if kind==1:
   if encoding not in (0,1,2):raise ValueError('Codificación G-code no compatible')
   value=raw if encoding==0 else meatpack(raw);gcode=True
  else:
   if encoding!=0:raise ValueError('Metadatos BGCode no compatibles')
   value=b''.join(b'; '+line+b'\n' for line in raw.splitlines())
  total+=len(value)
  if total>LIMIT:raise ValueError('El G-code expandido supera 512 MB')
  parts.append(value)
 if not gcode:raise ValueError('El archivo binario no contiene bloques G-code')
 return b''.join(parts).decode('utf-8-sig')
