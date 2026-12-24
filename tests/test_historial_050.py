"""050: el historial de Costos muestra el nombre real del trabajo, no el nombre de envío «Imaquina_<id>.gcode»."""
import sys, threading, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import costos


class Motor:
    lock = threading.RLock()
    jobs = {'776520d4085145c89755cb7ab6bd645f': dict(id='776520d4085145c89755cb7ab6bd645f', name='U1 Starship_Encajes_Con_Aros.3mf',
                report=dict(scope='plate', plates=[{'id': '1'}, {'id': '4'}], plateName='Engines & Hot Stage')),
            'aaaabbbbccccdddd': dict(id='aaaabbbbccccdddd', name='Llavero.3mf', report=dict(scope='plate', plates=[{'id': '1'}], plateName='Placa 1'))}


class NombreReal(unittest.TestCase):
    def test_nombre_del_trabajo_y_placa(self):
        t = costos._titles(Motor)
        self.assertEqual(costos._shown('Imaquina_776520d40851.gcode', t), 'U1 Starship_Encajes_Con_Aros · Engines & Hot Stage')
        self.assertEqual(costos._shown('Imaquina_776520d40851_a1b2c3.3mf', t), 'U1 Starship_Encajes_Con_Aros · Engines & Hot Stage')

    def test_una_sola_placa_sin_nombre_de_placa(self):
        self.assertEqual(costos._shown('Imaquina_aaaabbbbcccc.gcode', costos._titles(Motor)), 'Llavero')

    def test_otros_nombres_no_cambian(self):
        t = costos._titles(Motor)
        for n in ('Grid_Fin_PLA_2h32m.gcode', 'Imaquina_ffffffffffff.gcode', '', None):
            self.assertEqual(costos._shown(n, t), n)


if __name__ == '__main__':
    unittest.main()
