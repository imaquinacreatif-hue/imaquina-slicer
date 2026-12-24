"""Latest-frame distribution without database/network work under capture lock."""
import time

def latest_frames(h,validate):
 stamp=0;next_validation=0
 while not h.stopped.is_set():
  h.used=time.monotonic()
  # Fleet/database validation can block. Never hold the producer's condition here.
  if h.used>=next_validation:
   validate();next_validation=time.monotonic()+1
  with h.condition:
   h.condition.wait_for(lambda:h.stopped.is_set() or h.updated!=stamp,timeout=10)
   if h.stopped.is_set() or time.time()-h.updated>5:break
   if not h.frame or h.updated==stamp:continue
   frame=h.frame;stamp=h.updated
  # Slow consumers get the newest frame next time; no queue of historical JPEGs.
  yield frame,stamp
