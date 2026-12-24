"""Validate a real sliced artifact; console help text is not a capability test."""
import re,shutil,time
from pathlib import Path

def verify_motor(engines,reference,timeout=90,progress=None):
    report=progress or (lambda *args:None)
    engines.detect();engines.executable('orca')
    reference=Path(reference)
    if not reference.is_file():raise RuntimeError('Falta el proyecto de comprobación del instalador')
    fixture=engines.directory/'proyectos/validacion';fixture.mkdir(parents=True,exist_ok=True)
    source=fixture/'referencia.3mf';shutil.copyfile(reference,source)
    options=engines.options('U1')
    if not all(options.get(k) for k in ('machines','processes','filaments')):raise RuntimeError('No se cargaron los perfiles incluidos de U1')
    printer=dict(id='self-check-u1',model='U1',slotCount=4)
    payload=dict(project=str(source),machine=options['machine']['id'],process=options['processes'][0]['id'],filaments=[options['filaments'][0]['id']]*4,colors=['#FF00FF','#FF0000','#00FF00','#000000'],reviewed=True)
    prepared=engines.prepare(printer,payload)['prepared']
    report('slicing','Generando G-code real del proyecto de referencia')
    jobid=engines.slice_prepared(printer,prepared['id'])['id'];deadline=time.monotonic()+timeout
    while not engines.jobs[jobid].get('gcode') and engines.jobs[jobid]['status']!='failed' and time.monotonic()<deadline:time.sleep(.1)
    job=engines.jobs[jobid]
    if not job.get('gcode'):
        log=engines.directory/'laminados'/jobid/'motor.log'
        detail=log.read_text(encoding='utf8',errors='replace')[-6000:] if log.exists() else ''
        raise RuntimeError('El laminado de comprobación falló: '+job['message']+'\n'+detail)
    code=Path(job['gcode']).read_text(encoding='utf8',errors='replace')
    tools=sorted(set(re.findall(r'^T([0-9]+)',code,re.M)))
    if tools!=['0','3']:raise RuntimeError('El resultado no conservó las herramientas T1 y T4 de la referencia')
    if len(code)<1000:raise RuntimeError('El G-code de comprobación está incompleto')
    return dict(ok=True,tools=tools,gcodeBytes=len(code))
