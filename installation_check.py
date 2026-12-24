"""Installer diagnostics independent from child process console redirection."""
import json,os,time,traceback
from pathlib import Path

class CheckReport:
    def __init__(self,path=None):
        value=path or os.environ.get('IMAQUINA_INSTALL_CHECK_REPORT')
        self.path=Path(value) if value else None
    def write(self,**fields):
        if not self.path:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        previous={}
        try:previous=json.loads(self.path.read_text(encoding='utf8'))
        except (OSError,ValueError):pass
        previous.update(fields,timestamp=time.time())
        temp=self.path.with_suffix('.pending');temp.write_text(json.dumps(previous,ensure_ascii=False,indent=2),encoding='utf8');os.replace(temp,self.path)
    def stage(self,name,message):self.write(state='running',stage=name,message=message)
    def success(self,version):self.write(state='passed',stage='complete',message='Servicio, interfaz, laminado y dependencias comprobados',version=version)
    def failure(self,error):self.write(state='failed',message=str(error),errorType=type(error).__name__,traceback=''.join(traceback.format_exception(error))[-12000:])
