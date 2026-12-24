"""The plate Orca slices for (and therefore the bed temperature in the G-code) follows the user's
choice, then the destination printer's plate, never Orca's silent "Cool Plate" fallback."""
import shutil,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from profile_catalog import Catalog
from settings_editor import PLATE_TEMPS

MODELS=['U1','Flashforge AD5X','Flashforge Creator 5 Pro','Creality Ender-3 V3 KE']

class BedType(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir=Path(tempfile.mkdtemp());cls.cat=Catalog(custom_directory=cls.dir)
    @classmethod
    def tearDownClass(cls):shutil.rmtree(cls.dir,ignore_errors=True)
    def pick(self,model):
        o=self.cat.options(model);m=next(v for v in o['machines'] if '0.4' in v['name']);o=self.cat.options(model,m['id'])
        pla=next(f for f in o['filaments'] if 'PLA' in f['name'] and 'Generic' in f['name']) if any('Generic PLA' in f['name'] for f in o['filaments']) else o['filaments'][0]
        return m['id'],o['processes'][0]['id'],pla['id']
    def test_printer_plate_used(self):
        for model in MODELS:
            with self.subTest(model=model):
                machine,process,fil=self.pick(model);mv=self.cat.item(machine,'machine');default=mv.get('default_bed_type') or self.cat.model_bed_type(machine,mv)
                merged,_,report=self.cat.settings(model,machine,process,[fil],['#FFFFFF'],dict(curr_bed_type='Cool Plate'))
                expected=default if default in PLATE_TEMPS else 'Cool Plate'
                self.assertEqual(merged['curr_bed_type'],expected,'printer plate, else the source project plate')
                self.assertEqual(report['bedType'],expected)
                self.assertEqual(report['bedTemps'][0],self.cat.item(fil,'filament')[PLATE_TEMPS[expected]][0])
                bare,_,_=self.cat.settings(model,machine,process,[fil],['#FFFFFF'])
                self.assertEqual(bare['curr_bed_type'],default if default in PLATE_TEMPS else 'Textured PEI Plate','never Orca Cool Plate fallback')
                print(model,'->',report['bedType'],report['bedTemps'],report['bedTempsInitial'])
    def test_user_choice_and_saved_temperature(self):
        model='U1';machine,process,fil=self.pick(model)
        saved=self.cat.save_personal(model,machine,fil,'filament','PLA 65',{'textured_plate_temp':65,'textured_plate_temp_initial_layer':65})
        merged,_,report=self.cat.settings(model,machine,process,[saved['id']],['#FFFFFF'])
        self.assertEqual((merged['curr_bed_type'],merged['textured_plate_temp'],merged['textured_plate_temp_initial_layer']),('Textured PEI Plate',['65'],['65']))
        self.assertEqual((report['bedTemps'],report['bedTempsInitial']),(['65'],['65']))
        proc=self.cat.save_personal(model,machine,process,'process','Placa lisa',{'curr_bed_type':'High Temp Plate'})
        merged,_,report=self.cat.settings(model,machine,proc['id'],[saved['id']],['#FFFFFF'])
        self.assertEqual(merged['curr_bed_type'],'High Temp Plate');self.assertEqual(report['bedType'],'High Temp Plate')
        with self.assertRaises(ValueError):self.cat.save_personal(model,machine,process,'process','x',{'curr_bed_type':'Lava Plate'})

    def test_panel_choice_wins(self):
        # 026: "Tipo de cama" del panel derecho manda sobre ajustes, impresora y proyecto; un valor desconocido se ignora.
        model='U1';machine,process,fil=self.pick(model)
        merged,_,report=self.cat.settings(model,machine,process,[fil],['#FFFFFF'],dict(curr_bed_type='Textured PEI Plate'),True,'High Temp Plate')
        self.assertEqual((merged['curr_bed_type'],report['bedType']),('High Temp Plate','High Temp Plate'))
        self.assertEqual(report['bedTemps'][0],self.cat.item(fil,'filament')['hot_plate_temp'][0])
        merged,_,_=self.cat.settings(model,machine,process,[fil],['#FFFFFF'],None,True,'Lava Plate')
        self.assertEqual(merged['curr_bed_type'],'Textured PEI Plate')

    def test_official_fan_values_and_retraction_warning(self):
        model='U1';machine,process,fil=self.pick(model)
        merged,_,report=self.cat.settings(model,machine,process,[fil,fil],['#FFFFFF','#000000'])
        close=[int(v) for v in merged['close_fan_the_first_x_layers']];full=[int(v) for v in merged['full_fan_speed_layer']]
        official=self.cat.item(fil,'filament')
        self.assertEqual(merged['full_fan_speed_layer'],official['full_fan_speed_layer']*2,'033: official values, unmodified')
        self.assertEqual(report['warnings'],[])
        risky=self.cat.save_personal(model,machine,fil,'filament','PLA retracción 10',{'filament_retraction_length':10})
        own=self.cat.save_personal(model,machine,fil,'filament','PLA ventilador propio',{'full_fan_speed_layer':0})
        merged,_,report=self.cat.settings(model,machine,process,[risky['id'],own['id']],['#FFFFFF','#000000'])
        self.assertEqual([w['slot'] for w in report['warnings']],[1]);self.assertIn('10 mm',report['warnings'][0]['text'])
        self.assertEqual(merged['full_fan_speed_layer'][1],'0','the user value is kept')

if __name__=='__main__':unittest.main(verbosity=2)
