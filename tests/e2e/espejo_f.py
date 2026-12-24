"""Prueba determinista de quiralidad: una F plana dibujada con ImaquinaModelViewer en vista superior.

Una cámara real mirando desde arriba (+Z hacia abajo) con +Y arriba en pantalla muestra la F legible.
Si la F aparece reflejada, la proyección del visor no es una transformación rígida (determinante < 0).
"""
import os, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

DEV = Path(os.environ.get('IMAQUINA_DEV') or Path(__file__).resolve().parents[3])
SANDBOX = Path(os.environ.get('IMAQUINA_SANDBOX') or DEV / 'sandbox')
TOKEN = (SANDBOX / 'datos' / 'acceso-local.key').read_text().strip()
OUT = DEV / 'pruebas' / 'salida'
JS = r"""
(opts) => {
  // F en el plano XY (mm), extruida 2 mm. Rectángulos: mástil, barra superior, barra media.
  const rects=[[40,20,48,80],[48,72,70,80],[48,48,64,55]], pos=[], idx=[];
  for(const [x0,y0,x1,y1] of rects){const b=pos.length/3;for(const z of [0,2])pos.push(x0,y0,z,x1,y0,z,x1,y1,z,x0,y1,z);
    const q=(a,b2,c,d)=>idx.push(b+a,b+b2,b+c,b+a,b+c,b+d);q(4,5,6,7);q(0,3,2,1);q(0,1,5,4);q(1,2,6,5);q(2,3,7,6);q(3,0,4,7);}
  const geometry={parts:[{id:'F',positions:new Float32Array(pos),indices:new Uint32Array(idx)}],bounds:[[40,20,0],[70,80,2]],dimensions:[30,60,2],bed:[100,100,100]};
  const host=document.createElement('div');host.style.cssText='position:fixed;left:0;top:0;width:500px;height:500px;z-index:99999;background:#000';
  const canvas=document.createElement('canvas');host.append(canvas);document.body.append(host);
  window.ImaquinaModelViewer.draw(canvas,geometry,{yaw:opts.yaw,tilt:opts.tilt,zoom:1,pan:[0,0],fitBed:true,colors:{F:'#ffffff'}});
  // Veredicto numérico: píxeles claros de la F a izquierda/derecha y arriba/abajo de su caja en pantalla.
  const c2=document.createElement('canvas');c2.width=canvas.width;c2.height=canvas.height;const g=c2.getContext('2d');g.drawImage(canvas,0,0);
  const d=g.getImageData(0,0,c2.width,c2.height).data,px=[];for(let y=0;y<c2.height;y++)for(let x=0;x<c2.width;x++){const i=(y*c2.width+x)*4;if(d[i]>200&&d[i+1]>200&&d[i+2]>200)px.push([x,y])}
  const xs=px.map(p=>p[0]),ys=px.map(p=>p[1]),cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
  return {renderer:canvas.dataset.renderer,handedness:canvas.dataset.handedness,pixels:px.length,left:px.filter(p=>p[0]<cx).length,right:px.filter(p=>p[0]>cx).length,top:px.filter(p=>p[1]<cy).length,bottom:px.filter(p=>p[1]>cy).length};
}"""
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu'])
    page = b.new_page(viewport={'width': 900, 'height': 700})
    page.goto(f"{os.environ.get('IMAQUINA_URL', 'http://127.0.0.1:8799')}/?access={TOKEN}"); page.wait_for_load_state('networkidle')
    r = page.evaluate(JS, {'yaw': 0, 'tilt': 1.5607})
    page.screenshot(path=str(OUT / 'espejo_F_superior.png'), clip={'x': 0, 'y': 0, 'width': 500, 'height': 500})
    b.close()
# Una F legible (no reflejada) tiene el mástil a la izquierda y las barras arriba: más masa a la izquierda y arriba.
legible = r['pixels'] > 500 and r['left'] > r['right'] * 1.5 and r['top'] > r['bottom'] * 1.3
print(json.dumps(r), 'F legible' if legible else 'F REFLEJADA O NO DIBUJADA')
sys.exit(0 if legible else 1)
