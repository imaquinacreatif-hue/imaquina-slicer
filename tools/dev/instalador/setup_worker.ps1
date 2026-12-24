param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
Set-Location -LiteralPath $Root
$env:PYTHONIOENCODING='utf-8';$env:PYTHONUTF8='1'
$candidate=$null
$committed=$false
$lastStage='inicializacion'
$activationBackup=$null
$previousPointer=$false
$pointerWritten=$false
$installedEntry=$null
$entryBackup=$null
$logFolder=Join-Path $env:LOCALAPPDATA 'ImaquinaSlicer\registros'
[IO.Directory]::CreateDirectory($logFolder)|Out-Null
$log=Join-Path $logFolder ('instalacion-'+[DateTime]::Now.ToString('yyyyMMdd-HHmmss')+'.log')
function Stage([string]$Text){$script:lastStage=$Text;[IO.File]::WriteAllText((Join-Path $Root 'stage.txt'),$Text,[Text.Encoding]::UTF8);Add-Content -LiteralPath $log -Value $Text -Encoding UTF8}
function Quote([string]$Value){'"'+[regex]::Replace([regex]::Replace($Value,'(\\*)"','$1$1\"'),'(\\+)$','$1$1')+'"'}
function Run([string]$Exe,[string[]]$Arguments){
 $out=Join-Path $Root 'paso-out.txt';$err=Join-Path $Root 'paso-err.txt'
 $line=($Arguments|ForEach-Object {Quote $_}) -join ' '
 $process=Start-Process -FilePath $Exe -ArgumentList $line -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -Wait -PassThru
 foreach($path in @($out,$err)){if(Test-Path -LiteralPath $path){Get-Content -LiteralPath $path|Out-File $log -Append -Encoding utf8}}
 if($process.ExitCode -ne 0){throw ('No se pudo completar un paso de instalacion. Codigo '+$process.ExitCode+'. Registro: '+$log)}
}
function RunInstaller([string]$Exe,[string[]]$Arguments,[int[]]$Allowed=@(0,3010)){
 $line=($Arguments|ForEach-Object {Quote $_}) -join ' '
 try{$process=Start-Process -FilePath $Exe -ArgumentList $line -WorkingDirectory $Root -Wait -PassThru}
 catch{if($_.Exception.NativeErrorCode -eq 740 -or $_.Exception.InnerException.NativeErrorCode -eq 740){$process=Start-Process -FilePath $Exe -ArgumentList $line -Verb RunAs -Wait -PassThru}else{throw}}
 if($process.ExitCode -notin $Allowed){throw ('No se pudo preparar '+[IO.Path]::GetFileName($Exe)+'; codigo '+$process.ExitCode)}
}
function AssertClosed{
 foreach($name in @('Local\ImaquinaSlicerDesktop','Local\ImaquinaPrintDesktop')){
  $created=$false;$m=New-Object Threading.Mutex($false,$name,[ref]$created);$m.Dispose()
  if( -not $created){throw 'Cierra Alebrije Slicer y Monitor/Print antes de instalar.'}
 }
}
function HasWebView{
 foreach($key in @('HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}','HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}')){
  $value=Get-ItemProperty -LiteralPath $key -Name pv -ErrorAction SilentlyContinue
  if($value -and $value.pv -match '^\d+\.\d+\.\d+\.\d+$' -and [version]$value.pv -gt [version]'0.0.0.0'){return $true}
 }
 return $false
}
try{
 AssertClosed
 Stage '1/8 - Verificando los componentes incluidos'
 if( -not [Environment]::Is64BitOperatingSystem){throw 'Este instalador requiere Windows x64.'}
 if((New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($env:LOCALAPPDATA))).AvailableFreeSpace -lt 4GB){throw 'No hay espacio suficiente en el disco. Libera al menos 4 GB y vuelve a intentarlo.'}
 $manifest=Get-Content -LiteralPath (Join-Path $Root 'install_manifest.json') -Raw -Encoding UTF8|ConvertFrom-Json
 if($manifest.version -ne '0.1.0-integrado.32' -or $manifest.files.Count -lt 60){throw 'El paquete esta incompleto.'}
 foreach($entry in $manifest.files){
  if($entry.path -match '(^[\\/]|\.\.|:)'){throw 'Ruta de componente no valida.'}
  $path=Join-Path $Root $entry.path
  if( -not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Item -LiteralPath $path).Length -ne $entry.bytes -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.sha256){throw ('Componente incompleto o alterado: '+$entry.path)}
 }
 Stage '2/8 - Preparando componentes de ventanas de Windows'
 $net=Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue
 if( -not $net -or $net.Release -lt 528040){
  RunInstaller (Join-Path $Root 'offline\dotnet48-offline.exe') @('/q','/norestart')
  $net=Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue
  if( -not $net -or $net.Release -lt 528040){throw 'Reinicia Windows para terminar de preparar .NET y vuelve a ejecutar este instalador.'}
 }
 $vc=Join-Path $Root 'offline\VC_redist.x64.exe'
 $vcVersion=[version]([regex]::Match((Get-Item -LiteralPath $vc).VersionInfo.ProductVersion,'\d+\.\d+\.\d+(?:\.\d+)?').Value)
 $installedVC=Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
 if( -not $installedVC -or $installedVC.Installed -ne 1 -or [version]($installedVC.Version -replace '^v','') -lt $vcVersion){RunInstaller $vc @('/install','/quiet','/norestart') @(0,3010,1638)}
 if( -not (HasWebView)){
  RunInstaller (Join-Path $Root 'offline\MicrosoftEdgeWebView2RuntimeInstallerX64.exe') @('/silent','/install')
  if( -not (HasWebView)){throw 'No se pudo preparar WebView2. Revisa los permisos de Windows.'}
 }
 Stage '3/8 - Preparando Python incluido automaticamente'
 $pythonDir=Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaBuildPython31313Offline'
 $python=Join-Path $pythonDir 'python.exe'
 # 032: no se da por hecho que Python siga bien aunque exista su carpeta o su registro: se comprueba y, si falta o esta
 # danado, se instala, se repara o se usa el mismo 3.13.13 que Windows ya tenga registrado en otra carpeta.
 $pythonOk={param($exe)if(-not $exe -or -not (Test-Path -LiteralPath $exe)){return $false};try{$null=& $exe -c 'import sys,struct,venv,ensurepip,ssl,sqlite3; sys.exit(0 if sys.version_info[:3]==(3,13,13) and struct.calcsize(chr(80))==8 else 1)' 2>$null;return $LASTEXITCODE -eq 0}catch{return $false}}
 if( -not (& $pythonOk $python)){
  $setup=Join-Path $Root 'offline\python-3.13.13-amd64.exe'
  RunInstaller $setup @('/quiet','InstallAllUsers=0',('TargetDir='+$pythonDir),'PrependPath=0','Include_launcher=0','Include_test=0','Include_doc=0','Include_pip=1','Include_tcltk=1') @(0,3010,1638)
  if( -not (& $pythonOk $python)){try{RunInstaller $setup @('/repair','/quiet')}catch{Add-Content -LiteralPath $log -Value ('Reparacion de Python: '+$_.ToString()) -Encoding UTF8}}
  if( -not (& $pythonOk $python)){
   foreach($key in @('HKCU:\Software\Python\PythonCore\3.13\InstallPath','HKLM:\SOFTWARE\Python\PythonCore\3.13\InstallPath')){
    $value=Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
    if($value -and $value.'(default)'){$other=Join-Path $value.'(default)' 'python.exe';if(& $pythonOk $other){$python=$other;break}}
   }
  }
  if( -not (& $pythonOk $python)){throw 'No se pudo preparar Python. Desinstala Python 3.13 desde Aplicaciones de Windows y vuelve a ejecutar este instalador.'}
 }
 Run $python @('-c','import sys,struct; assert sys.version_info[:3]==(3,13,13) and struct.calcsize("P")==8,"Runtime incompatible"')
 Stage '4/8 - Preparando una nueva version de Alebrije Slicer'
 $folder=Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaSlicer'
 [IO.Directory]::CreateDirectory((Join-Path $folder 'versions'))|Out-Null
 $versionName='0.1.0-integrado.32-'+[guid]::NewGuid().ToString('N')
 $candidate=Join-Path $folder ('versions\'+$versionName)
 [IO.Directory]::CreateDirectory($candidate)|Out-Null
 Add-Type -AssemblyName System.IO.Compression.FileSystem
 [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $Root 'application.zip'),$candidate)
 Copy-Item -LiteralPath (Join-Path $Root 'model') -Destination (Join-Path $candidate 'monitor_core\model') -Recurse
 Run $python @('-m','venv',(Join-Path $candidate '.venv'))
 $runtime=Join-Path $candidate '.venv\Scripts\python.exe'
 Stage '5/8 - Instalando las dependencias incluidas, sin descargas'
 $env:PIP_NO_INDEX='1';$env:PIP_DISABLE_PIP_VERSION_CHECK='1';$env:PIP_CONFIG_FILE='NUL'
 Run $runtime @('-m','pip','--isolated','install','--no-index','--find-links',(Join-Path $Root 'offline\wheels'),'--only-binary=:all:','--require-hashes','--disable-pip-version-check','--no-cache-dir','-r',(Join-Path $Root 'requirements-offline.lock'))
 Run $runtime @('-m','pip','check')
 Stage '6/8 - Comprobando servicio, interfaz y un laminado real; no se conectan impresoras'
 $checkReport=Join-Path $logFolder ('comprobacion-'+$versionName+'.json')
 $env:IMAQUINA_INSTALL_CHECK_REPORT=$checkReport
 $checkOut=Join-Path $logFolder ('comprobacion-'+$versionName+'-stdout.log')
 $checkErr=Join-Path $logFolder ('comprobacion-'+$versionName+'-stderr.log')
 $info=New-Object Diagnostics.ProcessStartInfo
 $info.FileName=$runtime;$info.Arguments=(Quote (Join-Path $candidate 'windows_desktop.py'))+' --self-check';$info.WorkingDirectory=$candidate
 $info.UseShellExecute=$false;$info.CreateNoWindow=$true;$info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
 $process=[Diagnostics.Process]::Start($info);$stdoutTask=$process.StandardOutput.ReadToEndAsync();$stderrTask=$process.StandardError.ReadToEndAsync();$deadline=[DateTime]::UtcNow.AddSeconds(180)
 while(-not $process.HasExited){
  if([DateTime]::UtcNow -gt $deadline){$process.Kill();$process.WaitForExit();throw 'La comprobacion supero 180 segundos. Consulta el informe de comprobacion en Ver registros.'}
  if(Test-Path -LiteralPath $checkReport){
   try{$check=Get-Content -LiteralPath $checkReport -Raw -Encoding UTF8|ConvertFrom-Json;[IO.File]::WriteAllText((Join-Path $Root 'stage.txt'),('6/8 - '+$check.message),[Text.Encoding]::UTF8)}catch{}
  }
  Start-Sleep -Milliseconds 250
 }
 $stdout=$stdoutTask.GetAwaiter().GetResult();$stderr=$stderrTask.GetAwaiter().GetResult()
 [IO.File]::WriteAllText($checkOut,$stdout,[Text.Encoding]::UTF8);[IO.File]::WriteAllText($checkErr,$stderr,[Text.Encoding]::UTF8)
 Add-Content -LiteralPath $log -Value ($stdout+"`r`n"+$stderr) -Encoding UTF8
 if(-not(Test-Path -LiteralPath $checkReport)){throw ('La comprobacion no genero informe. Codigo '+$process.ExitCode+'. Detalle: '+$stderr)}
 $check=Get-Content -LiteralPath $checkReport -Raw -Encoding UTF8|ConvertFrom-Json
 if($process.ExitCode -ne 0 -or $check.state -ne 'passed' -or $check.version -ne '0.1.0-integrado.32'){throw ('Fallo en '+$check.stage+': '+$check.message+' ['+$check.errorType+']. Informe: '+$checkReport)}
 AssertClosed
 Stage '7/8 - Instalando ejecutable y accesos directos'
 $entry=Join-Path $folder 'ImaquinaSlicer.exe'
 $installedEntry=$entry
 if(Test-Path -LiteralPath $entry){$entryBackup=Join-Path $Root 'previous-launcher.exe';Copy-Item -LiteralPath $entry -Destination $entryBackup}
 Copy-Item -LiteralPath (Join-Path $Root 'ImaquinaSlicer.exe') -Destination ($entry+'.pending') -Force
 if((Get-FileHash -LiteralPath ($entry+'.pending')).Hash -ne (Get-FileHash -LiteralPath (Join-Path $Root 'ImaquinaSlicer.exe')).Hash){throw 'El ejecutable copiado no coincide con el original.'}
 Move-Item -LiteralPath ($entry+'.pending') -Destination $entry -Force
 Copy-Item -LiteralPath (Join-Path $Root 'uninstall.ps1') -Destination (Join-Path $folder 'Desinstalar.ps1') -Force
 $shell=New-Object -ComObject WScript.Shell
 foreach($shortcut in @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Alebrije Slicer.lnk'),(Join-Path ([Environment]::GetFolderPath('Programs')) 'Alebrije Slicer.lnk'))){
  $link=$shell.CreateShortcut($shortcut);$link.TargetPath=$entry;$link.WorkingDirectory=$folder;$link.IconLocation=Join-Path $candidate 'web\alebrije.ico';$link.Save()
 }
 $key='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaSlicer'
 New-Item -Path $key -Force|Out-Null
 $properties=@{DisplayName='Alebrije Slicer 1.0';DisplayVersion='0.1.0-integrado.32';Publisher='Imaquina Creatif';InstallLocation=$folder;DisplayIcon=(Join-Path $candidate 'web\alebrije.ico');UninstallString=((Join-Path $env:SystemRoot 'System32\conhost.exe')+' --headless powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "'+(Join-Path $folder 'Desinstalar.ps1')+'"')}
 foreach($name in $properties.Keys){Set-ItemProperty -LiteralPath $key -Name $name -Value $properties[$name]}
 Stage '8/8 - Activando la version verificada; tus datos se conservan'
 $current=Join-Path $folder 'current.json'
 $previousPointer=Test-Path -LiteralPath $current
 if($previousPointer){Copy-Item -LiteralPath $current -Destination (Join-Path $folder 'previous.json') -Force}
 $pointer=@{version='0.1.0-integrado.32';directory=('versions\'+$versionName)}|ConvertTo-Json -Compress
 [IO.File]::WriteAllText(($current+'.pending'),$pointer,[Text.Encoding]::UTF8)
 if($previousPointer){
  $activationBackup=[IO.Path]::GetFullPath((Join-Path $folder ('current-before-'+$versionName+'.json')))
  [IO.File]::Replace([IO.Path]::GetFullPath($current+'.pending'),[IO.Path]::GetFullPath($current),$activationBackup)
 }else{[IO.File]::Move(($current+'.pending'),$current)}
 $pointerWritten=$true
 $activated=Get-Content -LiteralPath $current -Raw -Encoding UTF8|ConvertFrom-Json
 if($activated.version -ne '0.1.0-integrado.32' -or $activated.directory -ne ('versions\'+$versionName)){throw 'No coincide la version activada con la version comprobada.'}
 $committed=$true
 [IO.File]::WriteAllText((Join-Path $Root 'result.txt'),'OK',[Text.Encoding]::UTF8)
 exit 0
}catch{
 if(-not $committed){
  if($pointerWritten -and -not $previousPointer -and $current){Remove-Item -LiteralPath $current -Force -ErrorAction SilentlyContinue}
  if($activationBackup -and (Test-Path -LiteralPath $activationBackup)){Copy-Item -LiteralPath $activationBackup -Destination $current -Force}
  if($entryBackup -and (Test-Path -LiteralPath $entryBackup)){Copy-Item -LiteralPath $entryBackup -Destination $installedEntry -Force}
 }
 $_.ToString()|Out-File $log -Append -Encoding utf8
 [IO.File]::WriteAllText((Join-Path $Root 'result.txt'),('Etapa: '+$lastStage+"`r`n"+$_.Exception.Message+"`r`nRegistro: "+$log),[Text.Encoding]::UTF8)
 exit 1
}finally{
 if($candidate -and  -not $committed -and (Test-Path -LiteralPath $candidate)){
  Remove-Item -LiteralPath $candidate -Recurse -Force -ErrorAction SilentlyContinue
 }
}
