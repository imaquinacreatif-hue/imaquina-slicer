"""Bounded two-stage discovery: slow HTTP cannot starve TCP coverage.
Per-scan ownership seals late workers out of later diagnostics. No credentials.
"""
import concurrent.futures as futures,socket,threading,time

PORTS=(7125,9999,8898,80,8080,5000,4408,4409,8883,3030,8888)

def scan(hosts,announced,deadline,identify):
 guard=threading.Lock();active=True;events={ip:[] for ip in hosts};done_ports={ip:set() for ip in hosts};started={ip:set() for ip in hosts};identified={};rows=[]
 plans={ip:list(dict.fromkeys([p for p in announced.get(ip,[]) if type(p) is int and 1<=p<=65535]+list(PORTS))) for ip in hosts}
 def report(ip,stage,code,port=None):
  with guard:
   if active and ip in events and len(events[ip])<40:events[ip].append(dict(stage=stage,code=code,port=port))
 def tcp(ip,port):
  with guard:
   if not active or time.monotonic()>=deadline:return None
   started[ip].add(port)
  code='open'
  try:
   with socket.create_connection((ip,port),timeout=.2):pass
  except (TimeoutError,socket.timeout):code='timeout'
  except ConnectionRefusedError:code='refused'
  except OSError:code='unreachable'
  with guard:
   if active:done_ports[ip].add(port)
  report(ip,'tcp',code,port)
  return (ip,port) if code=='open' else None
 def identity(ip,port):
  if time.monotonic()>=deadline:return None
  report(ip,'identify','started',port)
  try:row=identify(ip,port,report)
  except Exception:row=None
  report(ip,'identify','identified' if row else 'no-verified-api',port)
  with guard:
   if active:identified[(ip,port)]=bool(row)
  return row
 tcp_pool=futures.ThreadPoolExecutor(max_workers=64);api_pool=futures.ThreadPoolExecutor(max_workers=16)
 tcp_jobs=set();api_jobs=set()
 try:
  # Breadth first across every IP, prioritizing advertised/standard Moonraker.
  for index in range(max((len(v) for v in plans.values()),default=0)):
   for ip,ports in plans.items():
    if index<len(ports):tcp_jobs.add(tcp_pool.submit(tcp,ip,ports[index]))
  while (tcp_jobs or api_jobs) and time.monotonic()<deadline:
   complete,_=futures.wait(tcp_jobs|api_jobs,timeout=min(.1,max(0,deadline-time.monotonic())),return_when=futures.FIRST_COMPLETED)
   for job in complete:
    if job in tcp_jobs:
     tcp_jobs.remove(job);opened=job.result()
     if opened:api_jobs.add(api_pool.submit(identity,*opened))
    else:
     api_jobs.remove(job);row=job.result()
     if row:rows.append(row)
  with guard:
   active=False
   diagnostics=[]
   for ip,ports in plans.items():
    count=len(done_ports[ip]);coverage='completa' if count==len(ports) else 'parcial' if started[ip] else 'no comprobada'
    waiting=[p for p in ports if p not in done_ports[ip]]
    diagnostics.append(dict(ip=ip,coverage=coverage,portsPlanned=len(ports),portsCompleted=count,portsPending=waiting,identityPending=[e['port'] for e in events[ip] if e['stage']=='identify' and e['code']=='started' and (ip,e['port']) not in identified],events=list(events[ip])))
  return dict(rows=rows,diagnostics=diagnostics,limited=bool(tcp_jobs or api_jobs),hostsPlanned=len(hosts),hostsCompleted=sum(d['coverage']=='completa' for d in diagnostics),budgetSeconds=35)
 finally:
  with guard:active=False
  tcp_pool.shutdown(wait=False,cancel_futures=True);api_pool.shutdown(wait=False,cancel_futures=True)
