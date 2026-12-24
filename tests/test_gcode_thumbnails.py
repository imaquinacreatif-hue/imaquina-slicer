"""Thumbnails embedded from Orca's plate render: sizes from the profile, readable the way
Moonraker reads them, and not a single print line changed."""
import io,re,shutil,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import gcode_thumbnails as gt
from PIL import Image

def moonraker_like(text):
    # Same rules as Moonraker's metadata extractor: header "WxH length", "; "-prefixed base64 lines.
    found=[]
    for m in re.finditer(r'^; (thumbnail|thumbnail_JPG|thumbnail_QOI) begin (\d+)x(\d+) (\d+)\s*\n(.*?)^; \1 end',text,re.M|re.S):
        data=''.join(l[2:].strip() for l in m[5].splitlines() if l.startswith('; '))
        assert len(data)==int(m[4]),(len(data),m[4])
        found.append((int(m[2]),int(m[3]),m[1],data))
    return found

def print_lines(path):
    return [l for l in Path(path).read_text(encoding='utf8',errors='replace').splitlines() if not l.startswith(';') and l.strip()]

def synthetic(folder,spec,fmt='PNG',header=True):
    image=Image.new('RGBA',(512,512),(0,0,0,0))
    for x in range(180,340):
        for y in range(200,320):image.putpixel((x,y),(230,60,90,255))
    buf=io.BytesIO();image.save(buf,'PNG')
    archive=folder/'resultado.3mf'
    with zipfile.ZipFile(archive,'w') as z:z.writestr('Metadata/plate_1.png',buf.getvalue());z.writestr('Metadata/plate_1.gcode','G1 X1\n')
    gcode=folder/'resultado.gcode'
    body=('; HEADER_BLOCK_START\n; total layer number: 2\n; HEADER_BLOCK_END\n\n' if header else '')+'G28\nG1 X10 Y10 E1\n;LAYER_CHANGE\nG1 Z0.4\n'
    body+='; CONFIG_BLOCK_START\n'+('; thumbnails = %s\n'%spec if spec is not None else '')+'; thumbnails_format = %s\n; CONFIG_BLOCK_END\n'%fmt
    gcode.write_text(body,encoding='utf8');return gcode,archive

class Synthetic(unittest.TestCase):
    def setUp(self):self.dir=Path(tempfile.mkdtemp())
    def tearDown(self):shutil.rmtree(self.dir,ignore_errors=True)
    def test_sizes_formats_and_print_lines(self):
        gcode,archive=synthetic(self.dir,'48x48/PNG, 300x300/PNG, 140x110')
        before=print_lines(gcode);report=gt.embed(gcode,archive)
        self.assertEqual(report['embedded'],['48x48/PNG','300x300/PNG','140x110/PNG'])
        self.assertEqual(print_lines(gcode),before)
        thumbs=gt.extract(gcode);self.assertEqual([(w,h) for w,h,_,_ in thumbs],[(48,48),(300,300),(140,110)])
        for w,h,_,data in thumbs:
            im=Image.open(io.BytesIO(data));self.assertEqual(im.size,(w,h))
            box=im.getchannel('A').getbbox();self.assertTrue(box and (box[2]-box[0]>=w*.8 or box[3]-box[1]>=h*.8),'part fills the frame')
        text=gcode.read_text(encoding='utf8');self.assertLess(text.index('; THUMBNAIL_BLOCK_START'),text.index('G28'));self.assertGreater(text.index('; THUMBNAIL_BLOCK_START'),text.index('; HEADER_BLOCK_END'))
        self.assertEqual(len(moonraker_like(text)),3)
        self.assertEqual(gt.embed(gcode,archive)['embedded'],[],'second pass adds nothing')
    def test_jpg_and_no_request(self):
        gcode,archive=synthetic(self.dir,'96x96/JPG',header=False);gt.embed(gcode,archive)
        (w,h,tag,data),=gt.extract(gcode);self.assertEqual((w,h,tag),(96,96,'thumbnail_JPG'));self.assertEqual(Image.open(io.BytesIO(data)).format,'JPEG')
        gcode,archive=synthetic(self.dir,None);before=gcode.read_bytes()
        self.assertEqual(gt.embed(gcode,archive)['embedded'],[]);self.assertEqual(gcode.read_bytes(),before)
    def test_missing_render_raises_and_keeps_file(self):
        gcode,archive=synthetic(self.dir,'48x48/PNG')
        with zipfile.ZipFile(archive,'w') as z:z.writestr('Metadata/plate_1.gcode','G1\n')
        before=gcode.read_bytes()
        with self.assertRaises(ValueError):gt.embed(gcode,archive)
        self.assertEqual(gcode.read_bytes(),before)

class RealSlices(unittest.TestCase):
    """Copies of real Orca 2.5.3 results from the isolated installation, one per printer model."""
    def test_real_results(self):
        bases=[ROOT.parent/'sandbox'/'datos'/'slicer'/'laminados',ROOT.parent/'pruebas'/'instalacion_aislada_023'/'localappdata'/'ImaquinaSlicer'/'datos'/'slicer'/'laminados']
        seen={}
        for folder in sorted(f for base in bases for f in base.glob('*')):
            g=folder/'resultado.gcode';a=folder/'resultado.3mf'
            if not(g.is_file() and a.is_file()):continue
            with g.open('rb') as f:f.seek(max(0,g.stat().st_size-1_500_000));tail=f.read().decode('utf8','replace')
            model=re.search(r'^; printer_model = (.*)$',tail,re.M)
            if model and model[1] not in seen:seen[model[1]]=folder
        if not seen:self.skipTest('sin laminados reales en esta máquina')
        for model,folder in seen.items():
            with self.subTest(model=model):
                tmp=Path(tempfile.mkdtemp())
                try:
                    g=shutil.copy(folder/'resultado.gcode',tmp/'resultado.gcode');a=folder/'resultado.3mf'
                    before=print_lines(g);sizes=gt.requested(Path(g));already=gt.has_thumbnails(Path(g));report=gt.embed(g,a)
                    # Laminados de la app desde 025 ya traen las miniaturas: no se duplican al volver a pasar.
                    self.assertTrue(report['ok']);self.assertEqual(report['embedded'],[] if already else ['%dx%d/%s'%s for s in sizes])
                    self.assertEqual(print_lines(g),before)
                    self.assertEqual(len(moonraker_like(Path(g).read_text(encoding='utf8',errors='replace'))),len(sizes))
                    w,h,_,data=max(gt.extract(g),key=lambda t:t[0]*t[1]);out=ROOT.parent/'pruebas'/'salida'/'miniaturas_025';out.mkdir(parents=True,exist_ok=True)
                    (out/(re.sub(r'\W+','_',model)+'_%dx%d.png'%(w,h))).write_bytes(data)
                finally:shutil.rmtree(tmp,ignore_errors=True)
        print('modelos:',', '.join(sorted(seen)))

if __name__=='__main__':unittest.main(verbosity=2)
