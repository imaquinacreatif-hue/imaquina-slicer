"""Creator-only preprocessing; approved detector and alert thresholds stay intact."""
from creator_support import is_creator
import creator_heads,vision_regions,creator_optics

def run(b,p,jpeg,infer):
 if not is_creator(p,getattr(b,'READINGS',{}).get(p['id'],{})):return infer(b,p,vision_regions.masked(jpeg,p.get('_visionZones',[])))
 detected=creator_heads.detect(jpeg,p['id'],p.get('autoHeadExclusion',True));p['_headZones']=[]
 for zone in detected:
  proposed=p.get('_visionZones',[])+p['_headZones']+[zone]
  if creator_optics.exclusion((100,100),proposed).mean()<=.70:p['_headZones'].append(zone)
 with creator_heads.LOCK:
  creator_heads.STATUS[p['id']]['excludedZones']=p['_headZones']
  creator_heads.STATUS[p['id']]['coverageLimited']=len(p['_headZones'])<len(detected)
 zones=p.get('_visionZones',[])+p['_headZones']
 return infer(b,p,vision_regions.masked(jpeg,zones))
