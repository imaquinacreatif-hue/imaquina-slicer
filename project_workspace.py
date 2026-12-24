"""Per-source/per-printer editable state; never modifies input files."""
import hashlib,json,os
from pathlib import Path
# 029: también la disposición que el usuario hizo después (separar, partes movidas, torre, duplicados independientes y
# placas añadidas): sin estas claves, al reabrir el proyecto se perdían. Se validan al preparar, como el resto.
KEYS={'machine','process','filaments','colors','mapping','paintMapping','colorChoice','keepDesign','keepDesignChosen','objectEdits','objectCopies',
      'shellSplits','objectCuts','partOffsets','towerPos','towerPosByPlate','objectClones','extraPlates','objectPlates','addedParts','heightRanges',
      'paintRegions','settingsRev'}  # 059: + partes añadidas y rangos; 065: settingsRev invalida el laminado al cambiar el contenido de un perfil/máquina/accesorio; paintRegions = pintado por región
def bed_of(value):
    """061: cama de la impresora (1, 2 o 3). La 1 usa la clave de siempre, así lo guardado antes sigue en su sitio."""
    value=str(value or '1').strip()
    if value not in ('1','2','3'):raise ValueError('Cama no válida')
    return value
def path_for(engines,printer,project,bed='1'):
    data=engines.model(project);bed=bed_of(bed)
    key=hashlib.sha256((data['sourceSha256']+'|'+printer['id']+('' if bed=='1' else '|cama:'+bed)).encode()).hexdigest()
    return engines.directory/'espacios'/(key+'.json')
def read(engines,printer,project,fresh=False,bed='1'):
    path=path_for(engines,printer,project,bed)
    # 053: «Abrir proyecto» carga el archivo tal como está guardado. Los cambios hechos aquí y no guardados (medidas,
    # posición, colores…) no se recuperan; lo guardado con «Guardar como» sí, porque va dentro del archivo.
    if fresh:
        import guardar_como
        return guardar_como.embedded(engines,printer,project)
    # 044: un archivo creado con «Guardar como» trae dentro su estado; se usa mientras no haya uno guardado aquí.
    if not path.is_file():
        import guardar_como
        return guardar_como.embedded(engines,printer,project)
    value=json.loads(path.read_text(encoding='utf8'))
    return value['workspace'] if value.get('model')==printer.get('model') else None
def clean(w):
    form=w.get('form',{}) if isinstance(w,dict) else None
    if not isinstance(w,dict) or not isinstance(form,dict):raise ValueError('Estado del proyecto no válido')
    return dict(form={k:form[k] for k in KEYS if k in form},plate=str(w.get('plate','1')),plateDimensions=w.get('plateDimensions',{}),syncPalette=w.get('syncPalette') is not False)
def write(engines,printer,payload):
    clean_state=clean(payload.get('workspace',{}))
    text=json.dumps(dict(model=printer.get('model'),workspace=clean_state),ensure_ascii=False)
    if len(text)>1000000:raise ValueError('Estado de proyecto demasiado extenso')
    path=path_for(engines,printer,payload.get('project'),payload.get('bed','1'));path.parent.mkdir(parents=True,exist_ok=True)
    with engines.lock:
        temp=path.with_suffix('.pending');temp.write_text(text,encoding='utf8');os.replace(temp,path)
    return dict(ok=True)
