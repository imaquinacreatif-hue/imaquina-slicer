"""Optional public documentation lookup. No uploaded jobs, keys, serials or images.
Only predeclared manufacturer HTTPS origins; never execute a downloaded response.
"""
import html,re,time,urllib.request,urllib.parse
import app_preferences
SOURCES={'flashforge':'https://wiki.flashforge.com/en/home','creality':'https://wiki.creality.com/en/home','bambu':'https://wiki.bambulab.com/','prusa':'https://help.prusa3d.com/','snapmaker':'https://wiki.snapmaker.com/'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def extract_specs(text):
 plain=html.unescape(re.sub(r'<[^>]+>',' ',text));plain=re.sub(r'\s+',' ',plain)
 dimensions=set()
 pattern=r'(?:build volume|printing volume|print volume|volume d.impression|volumen de impresi.n|打印尺寸|成型尺寸)[^\d]{0,100}(\d{2,4}(?:\.\d+)?)\s*[×xX*]\s*(\d{2,4}(?:\.\d+)?)\s*[×xX*]\s*(\d{2,4}(?:\.\d+)?)\s*mm'
 for values in re.findall(pattern,plain,re.I):
  dims=tuple(float(v) for v in values)
  if all(50<=v<=2000 for v in dims):dimensions.add(dims)
 heads={int(v) for v in re.findall(r'(?:extruder quantity|number of extruders|physical nozzle count)[^\d]{0,40}(\d{1,2})(?!\d)',plain,re.I) if 1<=int(v)<=16}
 result={}
 if len(dimensions)==1:result['bedSize']=list(dimensions.pop())
 if len(heads)==1:result['physicalHeadCount']=heads.pop()
 return result

def apply_specs(b,p,result):
 specs=result.get('specifications') or {}
 if not specs or not app_preferences.load(b.DATA)['internetAllowed']:return False
 with b.LOCK,b.connect() as c:
  live=b.printer(p['id'])
  identity=lambda v:[v.get(k) for k in ('brand','model','catalogId')]
  if not live or identity(live)!=identity(p):return False
  reading=b.READINGS.get(p['id'],{});detail=(reading.get('nativeNotices') or {}).get('detail') or {};updated=dict(live);fields=[]
  if 'bedSize' in specs and not live.get('bedSize') and not detail.get('measure'):updated['bedSize']=specs['bedSize'];fields.append('bedSize')
  if 'physicalHeadCount' in specs and not live.get('physicalHeadCount') and not reading.get('nozzleCount'):updated['physicalHeadCount']=specs['physicalHeadCount'];fields.append('physicalHeadCount')
  if not fields:return False
  updated.update(technicalSpecsIdentity=identity(live),technicalSpecsSource=result['sources'][0],autoSpecificationFields=fields);b.write(c,'printer',updated)
 return True

def lookup(b,p):
 if not app_preferences.load(b.DATA)['internetAllowed']:return dict(status='permission-required',sources=[])
 brand=str(p.get('brand','')).lower();key=next((k for k in SOURCES if k in brand),None)
 if not key:return dict(status='unsupported-source',sources=[])
 # Bare manufacturer index: no identifying query parameters are transmitted.
 url=SOURCES[key]
 model=re.sub(r'[^a-z0-9]','',str(p.get('model','')).lower())
 if key=='flashforge' and 'creator5' in model:url='https://wiki.flashforge.com/en/creator-series/creator-5-series/manual/intro-creator-5'
 elif key=='flashforge' and 'ad5x' in model:url='https://wiki.flashforge.com/en/FAQ/faq-for-ad5x'
 elif key=='creality' and 'ender3v3ke' in model:url='https://wiki.creality.com/en/ender-series/ender-3-v3-ke'
 try:
  request=urllib.request.Request(url,headers={'User-Agent':'ImaquinaPrint/3.0 public-documentation','Accept':'text/html'})
  with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(request,timeout=6) as response:
   if 'text/html' not in response.headers.get('Content-Type',''):return dict(status='unavailable',sources=[])
   text=response.read(256000).decode('utf-8','replace')
  # Unknown models: follow at most one model-labelled link on the SAME official
  # origin. Never follow arbitrary instructions, scripts or external links.
  model_tokens=re.findall(r'[a-z0-9]+',str(p.get('model','')).lower())
  links=[]
  if len(model_tokens)>=2 and url==SOURCES[key]:
   for href,label in re.findall(r'<a\b[^>]*href=[\"\']([^\"\']+)[\"\'][^>]*>(.*?)</a>',text,re.S|re.I):
    label=re.sub('<[^>]+>',' ',html.unescape(label)).lower();target=urllib.parse.urljoin(url,html.unescape(href));u=urllib.parse.urlsplit(target)
    if all(token in label for token in model_tokens) and u.scheme=='https' and u.netloc==urllib.parse.urlsplit(url).netloc and not u.query and not u.fragment and target not in links:links.append(target)
   if len(links)==1:
    url=links[0]
    with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(urllib.request.Request(url,headers={'User-Agent':'ImaquinaPrint/3.0 public-documentation'}),timeout=6) as response:text=response.read(256000).decode('utf-8','replace')
  title=re.search(r'<title[^>]*>(.*?)</title>',text,re.S|re.I)
  specific=url!=SOURCES[key]
  return dict(status='reference-available',sources=[dict(url=url,title=html.unescape(re.sub('<[^>]+>','',title[1]))[:160] if title else key,checkedAt=int(time.time()*1000))],specifications=extract_specs(text) if specific else {},configurationApplied=False)
 except Exception:return dict(status='unavailable',sources=[dict(url=url)],configurationApplied=False)
