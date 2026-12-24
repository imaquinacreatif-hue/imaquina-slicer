"""033: un laminado reutilizado guarda la ruta de su 3MF, y los que se guardaron sin ella se reparan al abrir."""
import hashlib,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from workflow import Workflow

class JobOutput(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True);self.addCleanup(self.tmp.cleanup);self.dir=Path(self.tmp.name)
    def job(self,uid,**extra):
        f=self.dir/'laminados'/uid;f.mkdir(parents=True);(f/'resultado.3mf').write_bytes(b'tresmf');(f/'resultado.gcode').write_bytes(b'G1 X1\n')
        h=lambda n:hashlib.sha256((f/n).read_bytes()).hexdigest()
        d=dict(id=uid,printer='p',status='completed',created=1,stats={},gcode=str(f/'resultado.gcode'),outputSha256=h('resultado.3mf'),gcodeSha256=h('resultado.gcode'),contentKey='k',**extra)
        (f/'resultado.json').write_text(json.dumps(d),encoding='utf8');return f
    def test_repara_los_guardados(self):
        f=self.job('a'*32,output='');w=Workflow(self.dir,auto_detect=False)
        self.assertEqual(w.artifact('a'*32,'output'),f/'resultado.3mf')
    def test_reutilizado_se_puede_enviar(self):
        f=self.job('a'*32,output='');w=Workflow(self.dir,auto_detect=False)
        uid='b'*32;new=self.dir/'laminados'/uid;new.mkdir();w.jobs[uid]=dict(id=uid,printer='p',status='running',created=2,output='',contentKey='k')
        self.assertTrue(w._reuse_slice(uid,new,'k'));self.assertEqual(w.artifact(uid,'output'),new/'resultado.3mf')
        self.assertEqual(json.loads((new/'resultado.json').read_text('utf8'))['output'],str(new/'resultado.3mf'))
if __name__=='__main__':unittest.main(verbosity=2)
