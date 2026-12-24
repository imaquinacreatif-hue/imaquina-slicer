"""054: XML de 3MF con prefijos sin declarar (Orca, Snapmaker Orca, Bambu y Creality los aceptan)."""
import io, sys, unittest, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xml.etree.ElementTree as ET
import mesh_io, project_model

CONFIG = b'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="3"><metadata key="extruder" value="1"/>
    <part id="2" subtype="normal_part"><metadata key="name" value="COACH"/>
   <slic3rpe:shape scale="1" depth="1"/>
   <slic3rpe:text text="COACH" style_name="NORMAL"/>
    </part></object>
</config>'''

class Prefijos(unittest.TestCase):
    def test_config_con_prefijo_sin_declarar(self):
        with self.assertRaises(ET.ParseError): ET.fromstring(CONFIG)
        root = project_model.xml(CONFIG)
        self.assertEqual(root.find('object/part/metadata').get('value'), 'COACH')
        texto = ET.tostring(root, encoding='unicode')
        self.assertIn('slic3rpe:text', texto)  # el prefijo se conserva al volver a escribir
        self.assertNotIn('ns0:', texto)

    def test_xml_valido_no_cambia(self):
        ok = b'<config xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06"><slic3rpe:text text="A"/></config>'
        self.assertEqual(mesh_io.declare_prefixes(ok), ok)
        self.assertEqual(project_model.xml(ok)[0].get('text'), 'A')

    def test_sigue_rechazando_entidades(self):
        with self.assertRaises(ValueError): project_model.xml(b'<!DOCTYPE x [<!ENTITY a "b">]><config>&a;<p:x/></config>')

    def test_modelo_con_prefijo_sin_declarar(self):
        model = (b'<?xml version="1.0"?><model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
                 b'<resources><object id="1" type="model"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
                 b'<vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2" slic3rpe:mmu_segmentation="4"/>'
                 b'</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z: z.writestr('3D/3dmodel.model', model)
        with zipfile.ZipFile(buf) as z: objects, build, factor = mesh_io.parse_model(z, '3D/3dmodel.model')
        self.assertEqual(len(objects['1']['triangles']), 1)
        self.assertEqual(build[0]['objectid'], '1')

if __name__ == '__main__': unittest.main()
