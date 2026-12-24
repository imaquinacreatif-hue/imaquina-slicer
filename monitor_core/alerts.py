"""Server-side incident clock. Commands are injected; cancel is never a command."""
import uuid
class Incident:
 def __init__(self,printer,job,now,simulated=False):
  self.simulated=simulated;self.id=uuid.uuid4().hex;self.printer=printer;self.job=job;self.started=now;self.count=1;self.status='alerting';self.deadline=now+15;self.error=None
 def tick(self,now):
  if self.status!='alerting':return False
  self.count=min(3,1+int(max(0,now-self.started)//5))
  if now>=self.deadline:self.status='pausing';return True
  return False
 def acknowledge(self):
  if self.status!='alerting':return False
  self.status='acknowledged';return True
 def payload(self):return dict(simulated=self.simulated,id=self.id,printer=self.printer,job=self.job,count=self.count,status=self.status,started=int(self.started*1000),deadline=int(self.deadline*1000),error=self.error,capture=getattr(self,'capture',None))
