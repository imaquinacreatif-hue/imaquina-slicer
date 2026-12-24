"""Bounded native HTTP transport. Credentials never follow redirects or origins."""
import ipaddress,json,math,urllib.parse,urllib.request
MAX_JSON=1_000_000;MAX_FILE=__import__('gcode_limits').MAX_GCODE_BYTES
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a):return None

def ip(value):
 a=ipaddress.ip_address(str(value))
 if not a.is_private or a.is_loopback or a.is_unspecified or a.is_multicast or a.version!=4:raise ValueError('Se requiere una IP privada IPv4 válida')
 return str(a)
def base(p):return 'http://'+ip(p['ip'])+':'+str(int(p.get('port',80)))
def same_origin(p,path):
 root=base(p);u=urllib.parse.urlsplit(urllib.parse.urljoin(root+'/',path));b=urllib.parse.urlsplit(root)
 if u.scheme!=b.scheme or u.hostname!=b.hostname or (u.port or 80)!=(b.port or 80) or u.username or u.password or u.fragment:raise ValueError('La ruta anunciada pertenece a otro servicio')
 if any(v=='..' for v in urllib.parse.unquote(u.path).split('/')):raise ValueError('Ruta anunciada no válida')
 return u.geturl()
def request(p,path,method='GET',body=None,limit=MAX_JSON):
 url=same_origin(p,path);handlers=[urllib.request.ProxyHandler({}),NoRedirect()];headers={'Accept':'application/json','Cache-Control':'no-store'}
 if p.get('protocol')=='prusalink' and p.get('authMode','digest')=='digest':
  manager=urllib.request.HTTPPasswordMgrWithDefaultRealm();manager.add_password(None,base(p)+'/',p.get('username') or 'maker',p.get('apiKey',''));handlers.append(urllib.request.HTTPDigestAuthHandler(manager))
 elif p.get('apiKey'):headers['X-Api-Key']=p['apiKey']
 if body is not None:headers['Content-Type']='application/json';body=json.dumps(body).encode()
 with urllib.request.build_opener(*handlers).open(urllib.request.Request(url,data=body,headers=headers,method=method),timeout=8) as response:
  data=response.read(limit+1)
  if len(data)>limit:raise ValueError('La respuesta excede el tamaño permitido')
  return data

def json_get(p,path):
 try:d=json.loads(request(p,path))
 except (ValueError,UnicodeError):raise ValueError('El servicio no devolvió JSON válido')
 if not isinstance(d,dict):raise ValueError('Respuesta JSON no reconocible')
 return d

def number(v,maximum=None):
 if isinstance(v,bool):return None
 try:n=float(v)
 except (ValueError,TypeError):return None
 return n if math.isfinite(n) and n>=0 and (maximum is None or n<=maximum) else None

def reading(status='unknown',**fields):
 return dict(ok=True,status=status,**fields)
