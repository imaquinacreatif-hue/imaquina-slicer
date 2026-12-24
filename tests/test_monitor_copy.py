"""026: tras enviar a una Flashforge queda una copia del 3MF donde el Monitor busca el archivo activo,
con el formato de sus propias capturas (<sha256>.3mf + .origin.json con el nombre remoto)."""
import json,re,shutil,sys,tempfile,types,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'monitor_core'))
from print_transport import retain_for_monitor

GCODE='; total layer number: 3\nG1 X1\n'
PNG=b'\x89PNGfake'


class MonitorCopy(unittest.TestCase):
    def setUp(self):self.dir=Path(tempfile.mkdtemp())
    def tearDown(self):shutil.rmtree(self.dir,ignore_errors=True)

    def package(self,name,payload=b'G1 X1\n'):
        path=self.dir/name
        with zipfile.ZipFile(path,'w') as z:z.writestr('Metadata/plate_1.gcode',payload)
        return path

    def test_copy_for_flashforge_only(self):
        b=types.SimpleNamespace(DATA=self.dir/'datos')
        src=self.package('flashforge_transfer.3mf')
        target=Path(retain_for_monitor(b,dict(protocol='flashforge'),src,'Imaquina_e1747d39f892.3mf'))
        self.assertEqual(target.parent,b.DATA/'creator_slicer_cache')
        self.assertEqual(target.read_bytes(),src.read_bytes(),'sin modelo que completar: copia idéntica')
        self.assertEqual(json.loads(target.with_suffix('.origin.json').read_text(encoding='utf-8')),{'name':'Imaquina_e1747d39f892.3mf'})
        self.assertIsNone(retain_for_monitor(b,dict(protocol='moonraker'),src,'x.gcode'),'U1/Moonraker: el Monitor descarga el G-code de la impresora')

    def test_model_filled_only_in_copy(self):
        b=types.SimpleNamespace(DATA=self.dir/'datos');src=self.dir/'resultado.3mf'
        with zipfile.ZipFile(src,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('Metadata/plate_1.gcode',GCODE);z.writestr('Metadata/plate_1.png',PNG)
            z.writestr('Metadata/project_settings.config',json.dumps({'printer_model':'Flashforge AD5X'}))
            z.writestr('Metadata/slice_info.config','<config><plate><metadata key="index" value="1"/><metadata key="printer_model_id" value=""/></plate></config>')
        before=src.read_bytes();target=Path(retain_for_monitor(b,dict(protocol='flashforge'),src,'Imaquina_x.3mf'))
        self.assertEqual(src.read_bytes(),before,'el archivo enviado no cambia')
        with zipfile.ZipFile(target) as z,zipfile.ZipFile(src) as o:
            self.assertIn('value="Flashforge-AD5X"',z.read('Metadata/slice_info.config').decode())
            for n in ('Metadata/plate_1.gcode','Metadata/plate_1.png'):self.assertEqual(z.read(n),o.read(n))
        norm=lambda v:re.sub(r'[^a-z0-9]','',v.lower()).replace('flashforge','')
        self.assertEqual(norm('Flashforge-AD5X'),norm('Flashforge AD5X'))

    def test_cache_is_bounded(self):
        b=types.SimpleNamespace(DATA=self.dir/'datos')
        for i in range(40):retain_for_monitor(b,dict(protocol='flashforge'),self.package(f'p{i}.3mf',f'G1 X{i}\n'.encode()),f'Imaquina_{i}.3mf')
        self.assertEqual(len(list((b.DATA/'creator_slicer_cache').glob('*.3mf'))),32)
        self.assertEqual(len(list((b.DATA/'creator_slicer_cache').glob('*.origin.json'))),32)


if __name__=='__main__':unittest.main(verbosity=2)
