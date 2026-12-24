"""035: genera nombres_oficiales.json con los nombres (es/fr) que usa el laminador oficial de cada marca instalado en este equipo.
Uso: python tools/dev/nombres_oficiales.py"""
import gettext, json, os, sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R))
import machine_settings as m, settings_editor as s

PF = Path(os.environ['ProgramFiles'])
MO = {'motor': R / 'motor/resources/i18n/{}/OrcaSlicer.mo', 'Snapmaker': PF / 'Snapmaker_Orca/resources/i18n/{}/Snapmaker_Orca.mo',
      'Flashforge': PF / 'Flashforge/Flash Studio Desktop/resources/i18n/{}/Orca-Flashforge.mo', 'BBL': PF / 'Bambu Studio/resources/i18n/{}/BambuStudio.mo',
      'Creality': sorted((PF / 'Creality').glob('*'))[-1] / 'resources/i18n/{}/CrealityPrint.mo'}
# Lo que ningún programa oficial traduce.
PROPIO = {'es': {'Undefine': 'Sin definir', 'Retract on top layer': 'Retraer en la capa superior', 'Nozzle Volume Type': 'Tipo de flujo de la boquilla', 'Marlin(legacy)': 'Marlin (antiguo)', 'Support control chamber temperature': 'Control de temperatura de la cámara', 'High Flow': 'Alto flujo', 'E3D High Flow': 'E3D alto flujo', 'TPU High Flow': 'TPU alto flujo', 'Zig Zag': 'Zigzag'},
          'fr': {'Undefine': 'Non défini', 'Retract on top layer': 'Rétracter sur la couche supérieure', 'Nozzle Volume Type': 'Type de débit de la buse', 'Marlin(legacy)': 'Marlin (ancien)', 'Support control chamber temperature': 'Contrôle de la température du caisson', 'High Flow': 'Haut débit', 'E3D High Flow': 'E3D haut débit', 'TPU High Flow': 'TPU haut débit', 'Zig Zag': 'Zigzag'}}


def main():
    ids = set(s.OFFICIAL_TEXTS) | {v for f in m.FIELDS for v in (f[0], f[1], f[3])} | {v for f in m.FIELDS if isinstance(f[4], dict) for v in f[4].values()} | set(m.FLOWS.values())
    ids = sorted({o for i in ids for o in i.split('|')})
    out = {'propio': PROPIO}
    for marca, ruta in MO.items():
        out[marca] = {}
        for lang in ('es', 'fr'):
            with open(str(ruta).format(lang), 'rb') as f:
                words = gettext.GNUTranslations(f)._catalog
            out[marca][lang] = {i: words[i] for i in ids if words.get(i)}
        print(marca, {k: len(v) for k, v in out[marca].items()}, 'de', len(ids))
    falta = [i for i in ids if not any(i in out[x]['es'] for x in out)]
    print('sin traducción (se usa el original o la otra forma):', falta)
    (R / 'nombres_oficiales.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
