"""Self-contained, per-user Windows installer. Included in the frozen EXE."""
import os,sys,shutil,sqlite3,subprocess,ctypes,base64
from pathlib import Path
from release_info import VERSION, BUILD_ID, file_digest
import json
def destination():
 return Path(os.environ['LOCALAPPDATA'])/'Programs'/'ImaquinaPrint'
def ps_literal(value):
 return "'"+str(value).replace("'","''")+"'"
def powershell(script):
 encoded=base64.b64encode(script.encode('utf-16le')).decode('ascii')
 result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-EncodedCommand',encoded],capture_output=True,creationflags=0x08000000)
 if result.returncode:raise RuntimeError('No se pudieron crear los accesos directos. Vuelve a ejecutar el instalador.')
def previous_is_running():
 from ctypes import wintypes
 create=ctypes.windll.kernel32.CreateMutexW;create.argtypes=[wintypes.LPVOID,wintypes.BOOL,wintypes.LPCWSTR];create.restype=wintypes.HANDLE
 handle=create(None,False,'Local\\ImaquinaPrintDesktop');running=ctypes.windll.kernel32.GetLastError()==183
 if handle:
  close=ctypes.windll.kernel32.CloseHandle;close.argtypes=[wintypes.HANDLE];close(handle)
 return running
def backup_database():
 data=Path(os.environ['LOCALAPPDATA'])/'ImaquinaPrint';db=data/'datos'/'taller.sqlite3'
 if not db.is_file():return
 from datetime import datetime
 folder=data/'respaldos';folder.mkdir(parents=True,exist_ok=True)
 target=folder/('antes-v'+VERSION+'-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
 with sqlite3.connect(str(db)) as source,sqlite3.connect(str(target)) as out:source.backup(out)
def install_files(source,folder):
 """Only application-owned files are replaced. Database is outside this folder."""
 folder.mkdir(parents=True,exist_ok=True);temporary=folder/'ImaquinaPrint.pending'
 try:
  expected=file_digest(source);shutil.copy2(source,temporary)
  if file_digest(temporary)!=expected:raise RuntimeError('La copia del EXE no coincide con la compilación nueva')
  os.replace(temporary,folder/'ImaquinaPrint.exe')
  if file_digest(folder/'ImaquinaPrint.exe')!=expected:raise RuntimeError('La aplicación instalada no pasó la verificación')
  receipt=folder/'installed-version.pending';receipt.write_text(json.dumps(dict(version=VERSION,build=BUILD_ID,sha256=expected)),encoding='utf-8');os.replace(receipt,folder/'installed-version.json')
 finally:
  if temporary.exists():temporary.unlink()
 icon=Path(__file__).resolve().parent/'imaquina.ico'
 if icon.is_file():shutil.copy2(icon,folder/'imaquina.ico')
def register_windows(folder):
 import winreg
 app=folder/'ImaquinaPrint.exe';icon=folder/'imaquina.ico'
 shortcut_script=f"""$ErrorActionPreference='Stop'
$exe={ps_literal(app)}
$folder={ps_literal(folder)}
$shell=New-Object -ComObject WScript.Shell
$paths=@((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Imaquina Print.lnk'),(Join-Path ([Environment]::GetFolderPath('Programs')) 'Imaquina Print.lnk'))
foreach($path in $paths){{$link=$shell.CreateShortcut($path);$link.TargetPath=$exe;$link.WorkingDirectory=$folder;$link.IconLocation={ps_literal(icon)};$link.Save()}}
"""
 powershell(shortcut_script)
 # Keep personal data in the existing LocalAppData/ImaquinaPrint folder on uninstall.
 uninstall=r"""$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
if([System.Windows.Forms.MessageBox]::Show('¿Desinstalar Imaquina Print? Tus datos y respaldos se conservarán. Cierra primero la aplicación.','Imaquina Print','YesNo') -ne 'Yes'){exit}
try{
 Remove-Item -LiteralPath (Join-Path $PSScriptRoot 'ImaquinaPrint.exe') -Force
 $paths=@((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Imaquina Print.lnk'),(Join-Path ([Environment]::GetFolderPath('Programs')) 'Imaquina Print.lnk'))
 foreach($path in $paths){if(Test-Path -LiteralPath $path){Remove-Item -LiteralPath $path -Force}}
 Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaPrint' -ErrorAction SilentlyContinue
 Remove-Item -LiteralPath (Join-Path $PSScriptRoot 'imaquina.ico') -ErrorAction SilentlyContinue
 [System.Windows.Forms.MessageBox]::Show('Aplicación desinstalada. Los datos y respaldos se conservaron.','Imaquina Print') | Out-Null
}catch{[System.Windows.Forms.MessageBox]::Show('Cierra Imaquina Print y vuelve a intentar la desinstalación.','Imaquina Print') | Out-Null;exit 1}
"""
 script=folder/'Desinstalar.ps1';script.write_text(uninstall,encoding='utf-8-sig')
 with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaPrint') as key:
  values={'DisplayName':'Imaquina Print','DisplayVersion':VERSION,'Publisher':'Imaquina Creatif','InstallLocation':str(folder),'DisplayIcon':str(icon),'UninstallString':f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{script}"'}
  for name,value in values.items():winreg.SetValueEx(key,name,0,winreg.REG_SZ,value)
  winreg.SetValueEx(key,'NoModify',0,winreg.REG_DWORD,1);winreg.SetValueEx(key,'NoRepair',0,winreg.REG_DWORD,1)
def ensure_installed():
 """True means installer handled this launch; False means start the installed app."""
 if os.name!='nt' or not getattr(sys,'frozen',False):return False
 target=destination()/'ImaquinaPrint.exe'
 if os.path.normcase(os.path.abspath(sys.executable))==os.path.normcase(os.path.abspath(target)):return False
 import tkinter as tk
 from tkinter import messagebox
 root=tk.Tk();root.title('Instalar Imaquina Print');root.geometry('550x310');root.resizable(False,False);root.configure(bg='#0d1927')
 tk.Label(root,text='IMAQUINA PRINT',font=('Segoe UI',24,'bold'),bg='#0d1927',fg='#f5a351').pack(pady=(25,8))
 tk.Label(root,text='Instalador '+('' if VERSION=='V.Alfa' else 'v')+VERSION+' · para este usuario',font=('Segoe UI',12),bg='#0d1927',fg='#d9eaf7').pack()
 tk.Label(root,text='Actualización: se conservarán los equipos y datos registrados.\nCierra la aplicación anterior antes de continuar.',font=('Segoe UI',11),bg='#0d1927',fg='#a8c0d5').pack(pady=16)
 status=tk.StringVar(value='');tk.Label(root,textvariable=status,font=('Segoe UI',10),bg='#0d1927',fg='#d9eaf7',wraplength=500).pack()
 def perform():
  if previous_is_running():messagebox.showwarning('Cierra la aplicación','Imaquina Print está abierto. Ciérralo y vuelve a pulsar Instalar.',parent=root);return
  import installation_data
  reset=False
  if installation_data.has_previous_data():
   keep=messagebox.askyesnocancel('Datos anteriores','¿Conservar datos anteriores? Sí: conservar. No: borrar impresoras, trabajos, calibraciones, preferencias y respaldos para empezar desde cero. Cancelar: no instalar.',parent=root,default=messagebox.YES)
   if keep is None:return
   reset=keep is False
  if reset:
   try:installation_data.validate_reset()
   except ValueError as error:messagebox.showerror('Datos anteriores',str(error),parent=root);return
  button.configure(state='disabled');status.set('Instalando la nueva interfaz…');root.update()
  try:
   if not reset:backup_database()
   install_files(Path(sys.executable),target.parent);register_windows(target.parent)
   if reset:installation_data.reset_after_install(confirmed=True)
   messagebox.showinfo('Instalación terminada','Abre Imaquina Print desde el acceso directo del escritorio.',parent=root)
   root.destroy();subprocess.Popen([str(target)],cwd=str(target.parent))
  except Exception:
   button.configure(state='normal');status.set('No se pudo terminar. Cierra la aplicación anterior e intenta nuevamente. ');messagebox.showerror('No se pudo instalar','No se pudo terminar la instalación. Revisa que haya espacio disponible y que la aplicación anterior esté cerrada.',parent=root)
 button=tk.Button(root,text='Instalar / actualizar',command=perform,font=('Segoe UI',12,'bold'),bg='#f5a351',fg='#211509',padx=20,pady=8);button.pack(pady=16)
 root.mainloop();return True
