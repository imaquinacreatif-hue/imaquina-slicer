"""Reject changes to protected behaviour before compiling an update."""
import ast,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def digest(data):return hashlib.sha256(data).hexdigest()
def canonical(node):
 if isinstance(node,ast.AST):
  return dict(node=type(node).__name__,fields={name:canonical(value) for name,value in ast.iter_fields(node) if not (name=='type_params' and value==[])})
 if isinstance(node,list):return [canonical(value) for value in node]
 if isinstance(node,bytes):return dict(bytesHex=node.hex())
 if node is Ellipsis:return dict(ellipsis=True)
 return node

def function_digest(node):
 return digest(json.dumps(canonical(node),sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii'))

def verify():
 manifest=json.loads((ROOT/'FUNCIONES_APROBADAS_BASE_28.json').read_text(encoding='utf-8'))
 errors=[]
 for name,expected in dict(manifest['protectedFiles'],**manifest['authorizedReplacementHashes'],**manifest['historicalManifestHashes']).items():
  if not (ROOT/name).is_file() or digest((ROOT/name).read_bytes())!=expected:errors.append(name)
 nodes=ast.parse((ROOT/'bridge.py').read_text(encoding='utf-8')).body
 for name,expected in manifest['bridgeFunctions'].items():
  found=next((x for x in nodes if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and x.name==name),None)
  if found is None or function_digest(found)!=expected:errors.append('bridge.'+name)
 detector=next(x for x in ast.parse((ROOT/'native_detector.py').read_text(encoding='utf-8')).body if isinstance(x,ast.ClassDef) and x.name=='NativeDetector')
 for name,expected in manifest['detectorProtectedMethods'].items():
  method=next((x for x in detector.body if isinstance(x,ast.FunctionDef) and x.name==name),None)
  if method is None or function_digest(method)!=expected:errors.append('NativeDetector.'+name)
 if errors:raise ValueError('Cambio de función aprobada no autorizado: '+', '.join(errors))
 return True
if __name__=='__main__':
 verify();print('Funciones aprobadas de base 2.2.28: verificadas')
