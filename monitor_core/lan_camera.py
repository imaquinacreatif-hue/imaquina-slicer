"""Passive MJPEG reuse from local slicer connections; never sends packets."""
import ctypes,os,struct,time,hashlib
from pathlib import Path
from lan_stream import Stream
class SlicerPorts:
 def __init__(self):self.at=0;self.ports=set()
 def __call__(self,port):
  if time.monotonic()-self.at>1:
   self.at=time.monotonic()
   try:self.ports=self.read()
   except (OSError,ValueError,AttributeError):self.ports=set()
  return port in self.ports
 def read(self):
  if os.name!='nt':return set()
  from ctypes import wintypes as w
  kernel=ctypes.WinDLL('kernel32',use_last_error=True);api=ctypes.WinDLL('iphlpapi')
  api.GetExtendedTcpTable.argtypes=[ctypes.c_void_p,ctypes.POINTER(w.DWORD),w.BOOL,w.ULONG,w.ULONG,w.ULONG];api.GetExtendedTcpTable.restype=w.DWORD
  kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];kernel.OpenProcess.restype=w.HANDLE
  kernel.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)];kernel.QueryFullProcessImageNameW.restype=w.BOOL;kernel.CloseHandle.argtypes=[w.HANDLE]
  size=w.DWORD();api.GetExtendedTcpTable(None,ctypes.byref(size),False,2,5,0)
  if not 4<=size.value<=4_000_000:return set()
  buffer=ctypes.create_string_buffer(size.value)
  if api.GetExtendedTcpTable(buffer,ctypes.byref(size),False,2,5,0):return set()
  raw=buffer.raw;count=struct.unpack_from('<I',raw)[0];owners={};ports=set()
  for i in range(min(count,(len(raw)-4)//24)):
   state,local,port,remote,rport,pid=struct.unpack_from('<6I',raw,4+i*24)
   if pid not in owners:
    handle=kernel.OpenProcess(0x1000,False,pid);name=ctypes.create_unicode_buffer(32768);n=w.DWORD(len(name))
    try:owners[pid]=bool(handle and kernel.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(n)) and any(v in Path(name.value).name.casefold() for v in ('flashstudio','flash studio','flashforge','flashprint','orca-flashforge','orcaslicer')))
    finally:
     if handle:kernel.CloseHandle(handle)
   if owners[pid]:ports.add(int.from_bytes(struct.pack('<I',port)[:2],'big'))
  return ports
class CameraEngine:
 def __init__(self,emit,owned=None):self.emit=emit;self.owned=owned or SlicerPorts();self.flows={}
 def feed(self,item,targets,now=None):
  if not item:return
  now=time.time() if now is None else now
  (source,sport,target,dport),seq,flags,payload=item
  matches=[p for p in targets if p.get('ip')==source and sport==8080 and p.get('cameraEnabled',True)]
  if len(matches)!=1 or not self.owned(dport):return
  p=matches[0];key=(source,target,dport)
  if flags&4:self.flows.pop(key,None);return
  if not payload:return
  f=self.flows.get(key)
  if not f or f['pid']!=p['id'] or now-f['last']>2:
   if len(self.flows)>=32:self.flows.pop(min(self.flows,key=lambda k:self.flows[k]['last']))
   f=self.flows[key]=dict(pid=p['id'],stream=Stream(seq),jpeg=b'',last=now,sent=0,frames=0)
  f['last']=now;s=f['stream']
  try:
   s.push(seq,payload)
   if len(s.data)+sum(len(v) for _,v in s.pending)>4_000_000:raise ValueError('camera gap')
   if s.pending and now-f.get('gap',now)>1:raise ValueError('camera gap')
   if s.pending:f.setdefault('gap',now)
   else:f.pop('gap',None)
   data=f['jpeg']+bytes(s.data);s.base+=len(s.data);s.data.clear();latest=None
   while True:
    start=data.find(b'\xff\xd8');end=data.find(b'\xff\xd9',start+2) if start>=0 else -1
    if end<0:break
    frame=data[start:end+2];data=data[end+2:]
    if len(frame)>100:latest=frame;f['frames']+=1
   start=data.find(b'\xff\xd8');f['jpeg']=data[start:] if start>=0 else data[-1:]
   if len(f['jpeg'])>2_000_000:raise ValueError('camera frame limit')
   if latest and now-f['sent']>=.1:f['sent']=now;self.emit(p,latest,now,f['frames'])
  except ValueError:self.flows.pop(key,None)
  for old in list(self.flows):
   if now-self.flows[old]['last']>10:self.flows.pop(old,None)
def stem(pid):return 'camera-'+hashlib.sha256(pid.encode()).hexdigest()[:24]
