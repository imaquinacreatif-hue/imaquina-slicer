<#
Instalación REAL en Windows, aislada de los datos e instalación del usuario.

Ejecuta el setup_worker.ps1 extraído del propio EXE (mismas 8 etapas que el instalador gráfico, incluida la
comprobación con laminado real) con LOCALAPPDATA redirigido a una carpeta de prueba. Solo se sustituyen dos efectos
que no dependen de LOCALAPPDATA y romperían la instalación real del usuario:
  - accesos directos de Escritorio/Inicio  -> <Prueba>\accesos
  - clave HKCU ...\Uninstall\ImaquinaSlicer -> HKCU:\Software\ImaquinaSlicerPruebaAislada (se borra al terminar)
  - mutex de "programa abierto" -> nombres de prueba (no obliga a cerrar la instalación real del usuario)
Python base: se copia el del usuario a la carpeta aislada para que la etapa 3 no ejecute el instalador de Python
(que registraría Python en HKCU). .NET, VC++ y WebView2 ya presentes se detectan y no se reinstalan.

Uso:
  powershell -ExecutionPolicy Bypass -File instalar_aislado.ps1 -Prueba C:\...\instalacion_aislada -Nuevo <022.exe> [-Anterior <020.exe>] [-Datos <carpeta datos de prueba>]
Con -Anterior se instala primero esa versión, se siembran datos de prueba y se actualiza a la nueva (conservación de datos).
#>
param(
  [Parameter(Mandatory=$true)][string]$Prueba,
  [Parameter(Mandatory=$true)][string]$Nuevo,
  [string]$Anterior,
  [string]$Datos
)
$ErrorActionPreference='Stop'
if($Prueba -notmatch 'aislad'){throw 'La carpeta de prueba debe contener "aislad" en su nombre (protección contra rutas reales).'}
$Prueba=[IO.Path]::GetFullPath($Prueba)
$LA=Join-Path $Prueba 'localappdata'
$informe=[ordered]@{inicio=(Get-Date).ToString('s');prueba=$Prueba;pasos=@()}
function Paso($nombre,$ok,$detalle){$script:informe.pasos+=[ordered]@{paso=$nombre;ok=[bool]$ok;detalle=$detalle};Write-Host (($(if($ok){'OK   '}else{'FALLA'}))+' '+$nombre+' '+$detalle)}

New-Item -ItemType Directory -Force -Path $LA,(Join-Path $Prueba 'accesos') | Out-Null
$realPython=Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaBuildPython31313Offline'
$pyAislado=Join-Path $LA 'Programs\ImaquinaBuildPython31313Offline'
if(-not (Test-Path -LiteralPath (Join-Path $pyAislado 'python.exe'))){
  if(-not (Test-Path -LiteralPath (Join-Path $realPython 'python.exe'))){throw 'No hay Python base del instalador en este equipo; esta prueba aislada no instalará Python en el registro del usuario.'}
  New-Item -ItemType Directory -Force -Path (Split-Path $pyAislado) | Out-Null
  Copy-Item -LiteralPath $realPython -Destination $pyAislado -Recurse
}

function Instalar([string]$exe,[string]$etiqueta){
  $dir=Join-Path $Prueba ('extraido-'+$etiqueta)
  if(Test-Path -LiteralPath $dir){Remove-Item -LiteralPath $dir -Recurse -Force}
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  # Igual que el stub: cola de 16 bytes, ZIP verificado con la huella que exige el propio stub.
  $f=[IO.File]::OpenRead($exe)
  try{
    $f.Seek(-16,[IO.SeekOrigin]::End)|Out-Null;$b=New-Object byte[] 16;$f.Read($b,0,16)|Out-Null
    $n=[BitConverter]::ToInt64($b,0);if([Text.Encoding]::ASCII.GetString($b,8,8) -ne 'IMAQ2215'){throw 'EXE sin cola IMAQ2215'}
    $stubLen=$f.Length-16-$n;$stub=New-Object byte[] $stubLen;$f.Position=0;$f.Read($stub,0,$stubLen)|Out-Null
    $z=Join-Path $dir 'fuentes.zip';$o=[IO.File]::Create($z);$f.Position=$stubLen;$buf=New-Object byte[] 1048576;$rest=$n
    while($rest -gt 0){$k=$f.Read($buf,0,[Math]::Min($rest,$buf.Length));$o.Write($buf,0,$k);$rest-=$k};$o.Close()
  }finally{$f.Dispose()}
  $ascii=[Text.Encoding]::ASCII.GetString($stub);$enc=[regex]::Match($ascii,'-EncodedCommand ([A-Za-z0-9+/=]+)').Groups[1].Value
  $cmd=[Text.Encoding]::Unicode.GetString([Convert]::FromBase64String($enc));$esperado=[regex]::Match($cmd,"Hash-ne '([0-9a-f]{64})'").Groups[1].Value
  $real=(Get-FileHash -LiteralPath $z -Algorithm SHA256).Hash.ToLowerInvariant()
  Paso "$etiqueta - ZIP interno con la huella que exige el stub" ($real -eq $esperado) $real
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [IO.Compression.ZipFile]::ExtractToDirectory($z,$dir);Remove-Item -LiteralPath $z
  $w=[IO.File]::ReadAllText((Join-Path $dir 'setup_worker.ps1'))
  $orig=$w
  $w=$w.Replace("[Environment]::GetFolderPath('Desktop')","'"+(Join-Path $Prueba 'accesos')+"'").Replace("[Environment]::GetFolderPath('Programs')","'"+(Join-Path $Prueba 'accesos')+"'")
  $w=$w.Replace("'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaSlicer'","'HKCU:\Software\ImaquinaSlicerPruebaAislada'")
  # La comprobación "programa cerrado" usa mutex de sesión: si el usuario tiene abierta su instalación real, la prueba
  # aislada (que escribe en otra carpeta) usa nombres de mutex propios en vez de obligarle a cerrar su programa.
  $w=$w.Replace("'Local\ImaquinaSlicerDesktop','Local\ImaquinaPrintDesktop'","'Local\ImaquinaSlicerPruebaAislada','Local\ImaquinaPrintPruebaAislada'")
  $sustituciones=([regex]::Matches($orig,"GetFolderPath\('(Desktop|Programs)'\)").Count)+([regex]::Matches($orig,'CurrentVersion\\Uninstall\\ImaquinaSlicer').Count)+([regex]::Matches($orig,'Local\\ImaquinaSlicerDesktop').Count)
  Paso "$etiqueta - solo se redirigen accesos, clave de desinstalación y mutex de programa abierto" ($sustituciones -eq 4 -and $w -notmatch 'GetFolderPath' -and $w -notmatch 'CurrentVersion\\Uninstall' -and $w -notmatch 'ImaquinaSlicerDesktop') "sustituciones=$sustituciones"
  [IO.File]::WriteAllText((Join-Path $dir 'setup_worker_aislado.ps1'),$w,(New-Object Text.UTF8Encoding($true)))
  $psi=New-Object Diagnostics.ProcessStartInfo
  $psi.FileName=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  $psi.Arguments='-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "'+(Join-Path $dir 'setup_worker_aislado.ps1')+'" -Root "'+$dir+'"'
  $psi.UseShellExecute=$false;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true;$psi.CreateNoWindow=$true
  $psi.EnvironmentVariables['LOCALAPPDATA']=$LA
  $t0=Get-Date;$p=[Diagnostics.Process]::Start($psi);$so=$p.StandardOutput.ReadToEndAsync();$se=$p.StandardError.ReadToEndAsync();$p.WaitForExit()
  $res=if(Test-Path (Join-Path $dir 'result.txt')){[IO.File]::ReadAllText((Join-Path $dir 'result.txt'))}else{'sin result.txt'}
  Paso "$etiqueta - instalación completa (8 etapas, comprobación con laminado real)" ($p.ExitCode -eq 0 -and $res -eq 'OK') ("{0:N0} s · {1}" -f ((Get-Date)-$t0).TotalSeconds,$res)
  $script:informe["salida_$etiqueta"]=($so.Result+"`n"+$se.Result)
}

$datosApp=Join-Path $LA 'ImaquinaSlicer\datos'
if($Anterior){
  Instalar $Anterior 'anterior'
  if($Datos){
    # Datos de prueba (impresoras con IPs de documentación, proyectos, espacios). Nunca datos reales.
    New-Item -ItemType Directory -Force -Path $datosApp | Out-Null
    Copy-Item -Path (Join-Path $Datos '*') -Destination $datosApp -Recurse -Force
  }
}
$antes=@{}
if(Test-Path -LiteralPath $datosApp){Get-ChildItem -LiteralPath $datosApp -Recurse -File | Where-Object {$_.FullName -notmatch '\\(registros|scene-cache|laminados|preparados|diagnosticos)\\'} | ForEach-Object {$antes[$_.FullName.Substring($datosApp.Length)]=(Get-FileHash -LiteralPath $_.FullName).Hash}}
Instalar $Nuevo 'nuevo'
$cur=Get-Content -LiteralPath (Join-Path $LA 'Programs\ImaquinaSlicer\current.json') -Raw | ConvertFrom-Json
Paso 'versión activa = nueva' ($cur.directory -like 'versions\*') ($cur.version+' '+$cur.directory)
if($Anterior){
  $prev=Get-Content -LiteralPath (Join-Path $LA 'Programs\ImaquinaSlicer\previous.json') -Raw | ConvertFrom-Json
  Paso 'versión anterior conservada para volver atrás' (Test-Path -LiteralPath (Join-Path $LA ('Programs\ImaquinaSlicer\'+$prev.directory))) ($prev.version)
}
$perdidos=@($antes.Keys | Where-Object {-not (Test-Path -LiteralPath ($datosApp+$_))})
Paso 'datos previos conservados (ningún archivo de datos eliminado)' ($perdidos.Count -eq 0) ("{0} archivos antes; perdidos: {1}" -f $antes.Count,($perdidos -join ', '))
$db=Join-Path $datosApp 'taller.sqlite3'
if(Test-Path -LiteralPath $db){Paso 'base de impresoras presente tras actualizar' $true $db}
Paso 'accesos creados solo en la carpeta de prueba' ((Get-ChildItem (Join-Path $Prueba 'accesos') -Filter *.lnk).Count -ge 1) ((Get-ChildItem (Join-Path $Prueba 'accesos') -Filter *.lnk | ForEach-Object Name) -join ', ')
Remove-Item -LiteralPath 'HKCU:\Software\ImaquinaSlicerPruebaAislada' -Recurse -Force -ErrorAction SilentlyContinue
$informe.fin=(Get-Date).ToString('s')
$informe | ConvertTo-Json -Depth 5 | Out-File -FilePath (Join-Path $Prueba 'INSTALACION_AISLADA.json') -Encoding utf8
if(@($informe.pasos | Where-Object {-not $_.ok}).Count){exit 1}else{exit 0}
