"""033: perfiles idénticos a los del programa oficial de cada marca, valor por valor, y sin ajustes propios del programa."""
import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from profile_catalog import Catalog,FILAMENT_NULLABLE,TEXT_KEYS

class Oficiales(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.cat=Catalog()
    def uid(self,kind,name):return self.cat.names[kind,name][0]
    def test_u1_generic_pla(self):
        m,_,r=self.cat.settings('U1',self.uid('machine','Snapmaker U1 (0.4 nozzle)'),self.uid('process','0.20mm Standard @Snapmaker U1 (0.4 nozzle)'),[self.uid('filament','Generic PLA @U1 0.4 nozzle')],['#FFFFFF'])
        esperado=dict(filament_flow_ratio=['0.98'],textured_plate_temp=['65'],textured_plate_temp_initial_layer=['65'],hot_plate_temp=['65'],nozzle_temperature=['220'],filament_max_volumetric_speed=['12'],filament_density=['1.24'],temperature_vitrification=['45'],enable_pressure_advance=['0'],close_fan_the_first_x_layers=['1'],full_fan_speed_layer=['0'])
        self.assertEqual({k:m.get(k) for k in esperado},esperado);self.assertNotIn('chamber_cooling_mode',m['machine_start_gcode'])
    def test_todo_valor_llega_al_motor(self):
        for model in ('U1','AD5X','Creator 5','Creator 5 Pro','Ender-3 V3 KE','Bambu Lab A1','Bambu Lab P1S'):
            o=self.cat.options(model)
            for f in o['filaments']:
                with self.subTest(model=model,material=f['name']):
                    mat=self.cat.item(f['id'],'filament');m,_,_=self.cat.settings(model,o['machine']['id'],o['processes'][0]['id'],[f['id']],['#FFFFFF'])
                    for k,v in mat.items():
                        if k in TEXT_KEYS or k.endswith('gcode') or 'distances_when_cut' in k:continue
                        self.assertEqual(m.get(k),[v[0] if v else ''],k)
            base=self.cat.item(o['machine']['id'],'machine')
            for k,v in base.items():
                if k not in mat and not k.endswith('gcode') and k not in TEXT_KEYS and 'distances_when_cut' not in k and k!='raft_first_layer_expansion' and not k.startswith('print') and k not in ('host_type','post_process'):self.assertEqual(m.get(k),v,model+' '+k)
    def test_origen(self):
        for model,programa in (('U1','Snapmaker Orca'),('AD5X','Flash Studio'),('Bambu Lab A1','Bambu Studio'),('Ender-3 V3 KE','Creality Print')):self.assertIn(programa,self.cat.options(model)['source'])
        self.assertFalse((ROOT/'catalog'/'OrcaFilamentLibrary').exists())
    def test_guardados_con_el_catalogo_anterior(self):
        for old,new in json.loads((ROOT/'catalog'/'migracion.json').read_text('utf8')).items():self.assertIn(new,self.cat.items);self.assertEqual(self.cat.current_id(old),new)
    def test_dos_materiales_distintos_conservan_sus_valores(self):
        o=self.cat.options('U1');ids=[f['id'] for f in o['filaments'] if f['name'].startswith(('Generic PLA @','Generic TPU @','Snapmaker PLA Basic @'))]
        m,_,_=self.cat.settings('U1',o['machine']['id'],o['processes'][0]['id'],ids,['#FFFFFF']*len(ids))
        for i,f in enumerate(ids):
            for k,v in self.cat.item(f,'filament').items():
                if k in TEXT_KEYS or k.endswith('gcode') or k not in m:continue
                self.assertEqual(m[k][i],v[0] if v else '',k)
if __name__=='__main__':unittest.main(verbosity=2)
