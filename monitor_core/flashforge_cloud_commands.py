"""Explicit vendor MQTT job requests. No broadcast login and no command replay."""
import ctypes as C,threading,time
from flashforge_cloud_native import CloudError,checked,encoded
class ReadData(C.Structure):_fields_=[('type',C.c_int),('data',C.c_void_p),('topic',C.c_void_p)]
STATUS=C.CFUNCTYPE(None,C.c_int,C.c_void_p);UPDATE=C.CFUNCTYPE(C.c_int,C.POINTER(C.c_void_p),C.c_void_p);READ=C.CFUNCTYPE(None,C.POINTER(ReadData),C.c_void_p)
class Settings(C.Structure):_fields_=[('clientId',C.c_char_p),('statusCallback',STATUS),('statusData',C.c_void_p),('updateCallback',UPDATE),('updateData',C.c_void_p),('readCallback',READ),('readData',C.c_void_p)]
class Write(C.Structure):_fields_=[('type',C.c_int),('data',C.c_void_p),('topic',C.c_char_p),('qos',C.c_int)]
class Job(C.Structure):_fields_=[('jobId',C.c_char_p),('action',C.c_char_p)]
class Config(C.Structure):_fields_=[('userTopic',C.c_char_p),('commonTopics',C.POINTER(C.c_char_p)),('commonTopicCnt',C.c_int)]
class Commands:
 def __init__(self,native):
  self.native=native;self.lib=native.lib;self.connection=C.c_void_p();self.connected=threading.Event();self.lock=threading.RLock();self.token=None
  specs={'fnet_getMqttConfig':(C.c_int,[C.c_char_p,C.c_char_p,C.POINTER(C.POINTER(Config)),C.c_int]),'fnet_freeMqttConfig':(None,[C.POINTER(Config)]),'fnet_createConnection':(C.c_int,[C.POINTER(C.c_void_p),C.POINTER(Settings)]),'fnet_connectionStop':(None,[C.c_void_p]),'fnet_freeConnection':(None,[C.c_void_p]),'fnet_connectionSend':(C.c_int,[C.c_void_p,C.POINTER(Write)]),'fnet_allocString':(C.c_void_p,[C.c_char_p,C.c_int])}
  for n,(result,args) in specs.items():native.bind(n,result,args)
  for n in ('fnet_freeSyncLoginInfo','fnet_freeSyncBindInfo','fnet_freeSyncOnlineInfo'):native.bind(n,None,[C.c_void_p])
  def status(value,_):self.connected.set() if value==0 else self.connected.clear()
  def update(pointer,_):
   try:
    self.configure();v=native.client.encode();pointer[0]=self.lib.fnet_allocString(v,len(v));return 0 if pointer[0] else 1
   except Exception:return 1
  def read(pointer,_):
   if not pointer:return
   d=pointer.contents
   try:
    if d.data:
     free={0:'fnet_freeString',3:'fnet_freeSyncLoginInfo',4:'fnet_freeSyncBindInfo',5:'fnet_freeSyncBindInfo',6:'fnet_freeSyncOnlineInfo',7:'fnet_freeSyncOnlineInfo',9:'fnet_freeString'}.get(d.type)
     if d.type==8:
      import flashforge_cloud_abi as A
      self.lib.fnet_freeDevDetail(C.cast(d.data,C.POINTER(A.fnet_dev_detail)))
     elif free:getattr(self.lib,free)(d.data)
   finally:
    if d.topic:self.lib.fnet_freeString(d.topic)
  self.callbacks=(STATUS(status),UPDATE(update),READ(read));self.settings=Settings(native.client.encode(),self.callbacks[0],None,self.callbacks[1],None,self.callbacks[2],None)
 def configure(self):
  if not self.token:raise CloudError('No hay autorización para el canal de control FlashForge.')
  p=C.POINTER(Config)()
  try:checked(self.lib.fnet_getMqttConfig(self.native.client.encode(),encoded(self.token['accessToken']),C.byref(p),3000))
  finally:
   if p:self.lib.fnet_freeMqttConfig(p)
 def send_job(self,token,device,job_id,action,deadline=None):
  if action not in ('pause','continue','cancel') or not job_id or not device.get('devTopic'):raise CloudError('Falta una orden o identidad de trabajo autorizada; no se envió ninguna solicitud.')
  with self.lock:
   if deadline is not None and time.monotonic()>=deadline:raise CloudError('Caducó la solicitud; no se envió la orden.')
   self.token=dict(token)
   if not self.connection:self.configure();checked(self.lib.fnet_createConnection(C.byref(self.connection),C.byref(self.settings)))
   remaining=4 if deadline is None else max(0,min(4,deadline-time.monotonic()))
   if not self.connection or not self.connected.wait(remaining):raise CloudError('No se confirmó el canal de control; no se envió la orden.')
   if deadline is not None and time.monotonic()>=deadline:raise CloudError('Caducó la solicitud; no se envió la orden.')
   job=Job(encoded(job_id),action.encode());request=Write(14,C.cast(C.byref(job),C.c_void_p),encoded(device['devTopic']),1)
   checked(self.lib.fnet_connectionSend(self.connection,C.byref(request)));return True
 def close(self):
  with self.lock:
   if self.connection:self.lib.fnet_connectionStop(self.connection);self.lib.fnet_freeConnection(self.connection);self.connection=C.c_void_p()
   self.connected.clear();self.token=None
