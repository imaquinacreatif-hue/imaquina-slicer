$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$data=Join-Path $env:LOCALAPPDATA 'ImaquinaSlicer'
$lang=$null
foreach($f in @((Join-Path $data 'datos\preferences.json'),(Join-Path $data 'instalacion.json'))){if(-not $lang){try{$lang=([IO.File]::ReadAllText($f)|ConvertFrom-Json).language}catch{}}}
if($lang -notin 'es','en','fr'){$lang=[Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName;if($lang -notin 'es','fr'){$lang='en'}}
$T=@{
es=@{open='Cierra Alebrije Slicer antes de desinstalar.';ask='¿Desinstalar Alebrije Slicer?';keep='Tus impresoras, proyectos y ajustes se conservan para cuando lo vuelvas a instalar.';wipe='Borrar todo: impresoras, proyectos, historial, calibraciones y ajustes (no se puede deshacer)';yes='Desinstalar';no='Cancelar';sure='Se borrarán para siempre estas carpetas, con tus impresoras, proyectos, historial y calibraciones:';cont='¿Continuar?';prep='Calculando lo que hay que borrar…';rem='Borrando';fin='Desinstalando Alebrije Slicer';done='Alebrije Slicer se desinstaló.';kept='Tus datos se conservaron.';wiped='También se borraron sus datos.';part='ATENCIÓN: esto no se pudo borrar. Reinicia el equipo, cierra los programas Imaquina y bórralo a mano:';clean='Comprobado: no quedó ningún dato del programa en este equipo.';more='y {0} más'}
en=@{open='Close Alebrije Slicer before uninstalling.';ask='Uninstall Alebrije Slicer?';keep='Your printers, projects and settings are kept for when you install it again.';wipe='Delete everything: printers, projects, history, calibrations and settings (cannot be undone)';yes='Uninstall';no='Cancel';sure='These folders will be deleted forever, with your printers, projects, history and calibrations:';cont='Continue?';prep='Working out what to delete…';rem='Deleting';fin='Uninstalling Alebrije Slicer';done='Alebrije Slicer was uninstalled.';kept='Your data was kept.';wiped='Its data was deleted too.';part='WARNING: this could not be deleted. Restart the computer, close the Imaquina programs and delete it by hand:';clean='Checked: no program data is left on this computer.';more='and {0} more'}
fr=@{open='Fermez Alebrije Slicer avant de le désinstaller.';ask='Désinstaller Alebrije Slicer ?';keep='Vos imprimantes, projets et réglages sont conservés pour une prochaine installation.';wipe='Tout supprimer : imprimantes, projets, historique, calibrations et réglages (irréversible)';yes='Désinstaller';no='Annuler';sure='Ces dossiers seront supprimés définitivement, avec vos imprimantes, projets, historique et calibrations :';cont='Continuer ?';prep='Calcul des éléments à supprimer…';rem='Suppression';fin='Désinstallation de Alebrije Slicer';done='Alebrije Slicer a été désinstallé.';kept='Vos données ont été conservées.';wiped='Ses données ont aussi été supprimées.';part='ATTENTION : ceci n''a pas pu être supprimé. Redémarrez, fermez les programmes Imaquina et supprimez-le à la main :';clean='Vérifié : il ne reste aucune donnée du programme sur cet ordinateur.';more='et {0} de plus'}
}[$lang]
$created=$false;$mutex=New-Object Threading.Mutex($false,'Local\ImaquinaSlicerDesktop',[ref]$created);$mutex.Dispose()
if( -not $created){[Windows.Forms.MessageBox]::Show($T.open,'Alebrije Slicer')|Out-Null;exit 1}
$form=New-Object Windows.Forms.Form;$form.Text='Alebrije Slicer';$form.ClientSize=New-Object Drawing.Size(520,230);$form.StartPosition='CenterScreen';$form.FormBorderStyle='FixedDialog';$form.MaximizeBox=$false;$form.MinimizeBox=$false;$form.TopMost=$true;$form.Font=New-Object Drawing.Font('Segoe UI',10)
$a=New-Object Windows.Forms.Label;$a.Text=$T.ask;$a.Font=New-Object Drawing.Font('Segoe UI',15,[Drawing.FontStyle]::Bold);$a.SetBounds(22,18,480,34);$form.Controls.Add($a)
$b=New-Object Windows.Forms.Label;$b.Text=$T.keep;$b.SetBounds(24,60,474,42);$form.Controls.Add($b)
$c=New-Object Windows.Forms.CheckBox;$c.Text=$T.wipe;$c.SetBounds(26,106,474,48);$form.Controls.Add($c)
$y=New-Object Windows.Forms.Button;$y.Text=$T.yes;$y.DialogResult='OK';$y.SetBounds(240,172,130,38);$form.Controls.Add($y)
$n=New-Object Windows.Forms.Button;$n.Text=$T.no;$n.DialogResult='Cancel';$n.SetBounds(380,172,118,38);$form.Controls.Add($n);$form.CancelButton=$n
if($form.ShowDialog() -ne 'OK'){exit 0}
$wipe=$c.Checked
$folder=Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaSlicer'
# 033: el Monitor anterior (Imaquina Print) deja sus registros aquí y el programa los volvía a importar al reinstalar.
# 034: también su carpeta de perfil móvil y los restos de instalaciones en la carpeta temporal.
$known=@($data,(Join-Path $env:LOCALAPPDATA 'ImaquinaPrint'),(Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaPrint'))
if($env:APPDATA){$known+=Join-Path $env:APPDATA 'ImaquinaPrint'}
foreach($x in @('ImaquinaSetup-*','ImaquinaSlicer-check-*')){$known+=@(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter $x -ErrorAction SilentlyContinue|ForEach-Object{$_.FullName})}
$all=@($known|Where-Object{Test-Path -LiteralPath $_})
if($wipe -and [Windows.Forms.MessageBox]::Show(($T.sure+"`r`n`r`n"+(@($all) -join "`r`n")+"`r`n`r`n"+$T.cont),'Alebrije Slicer','YesNo','Warning','Button2') -ne 'Yes'){exit 0}
foreach($shortcut in @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Alebrije Slicer.lnk'),(Join-Path ([Environment]::GetFolderPath('Programs')) 'Alebrije Slicer.lnk'))){Remove-Item -LiteralPath $shortcut -Force -ErrorAction SilentlyContinue}
Set-Location -LiteralPath $env:TEMP
$w=New-Object Windows.Forms.Form;$w.Text='Alebrije Slicer';$w.ClientSize=New-Object Drawing.Size(520,170);$w.StartPosition='CenterScreen';$w.FormBorderStyle='FixedDialog';$w.ControlBox=$false;$w.TopMost=$true;$w.Font=New-Object Drawing.Font('Segoe UI',10)
$h=New-Object Windows.Forms.Label;$h.Text=$T.fin;$h.Font=New-Object Drawing.Font('Segoe UI',14,[Drawing.FontStyle]::Bold);$h.SetBounds(22,16,380,32);$w.Controls.Add($h)
$pc=New-Object Windows.Forms.Label;$pc.Text='0 %';$pc.TextAlign='MiddleRight';$pc.Font=$h.Font;$pc.SetBounds(404,16,94,32);$w.Controls.Add($pc)
$bar=New-Object Windows.Forms.ProgressBar;$bar.Maximum=1000;$bar.Style='Continuous';$bar.SetBounds(24,60,474,24);$w.Controls.Add($bar)
$l=New-Object Windows.Forms.Label;$l.Text=$T.prep;$l.AutoEllipsis=$true;$l.SetBounds(24,98,474,44);$w.Controls.Add($l)
$w.Show();$w.Activate();[Windows.Forms.Application]::DoEvents()
$clock=[Diagnostics.Stopwatch]::StartNew();$script:last=-1000;$script:gone=0;$script:total=0
function Show-Step([string]$text,[switch]$force){
 if(-not $force -and $clock.ElapsedMilliseconds-$script:last -lt 80){return}
 $script:last=$clock.ElapsedMilliseconds
 if($script:total){$v=[int][Math]::Min(999,1000*$script:gone/$script:total);$bar.Value=$v+1;$bar.Value=$v;$pc.Text=('{0} %' -f [int][Math]::Floor($bar.Value/10))}
 $l.Text=$text;[Windows.Forms.Application]::DoEvents()
}
function Get-Short([string]$path){$path=$path.Substring(4);if($path.StartsWith($env:LOCALAPPDATA,'OrdinalIgnoreCase')){$path.Substring($env:LOCALAPPDATA.Length+1)}else{$path}}
# Lista plana de archivos y carpetas. Un enlace o unión de carpetas se quita sin entrar: lo de fuera no se toca.
function Get-Tree([string]$root){
 $files=New-Object 'Collections.Generic.List[string]';$dirs=New-Object 'Collections.Generic.List[string]';$stack=New-Object 'Collections.Generic.Stack[string]'
 $stack.Push('\\?\'+$root)
 while($stack.Count){
  $d=$stack.Pop();$dirs.Add($d)
  try{
   if(([IO.File]::GetAttributes($d) -band [IO.FileAttributes]::ReparsePoint) -and $dirs.Count -gt 1){continue}
   foreach($f in [IO.Directory]::GetFiles($d)){$files.Add($f)}
   foreach($x in [IO.Directory]::GetDirectories($d)){$stack.Push($x)}
  }catch{}
  Show-Step $T.prep
 }
 ,@($files,$dirs)
}
$targets=@($folder)+$(if($wipe){@($all)}else{@()})|Where-Object{Test-Path -LiteralPath $_}
$left=@();$trees=@{}
foreach($target in $targets){$tree=Get-Tree $target;$trees[$target]=$tree;$script:total+=$tree[0].Count+$tree[1].Count}
foreach($target in $targets){
 for($i=0;$i -lt 6 -and (Test-Path -LiteralPath $target);$i++){
  if($i){Start-Sleep -Milliseconds 800;$trees[$target]=Get-Tree $target}
  foreach($f in $trees[$target][0]){
   try{[IO.File]::Delete($f)}catch{try{[IO.File]::SetAttributes($f,'Normal');[IO.File]::Delete($f)}catch{}}
   if(-not $i){$script:gone++};Show-Step ($T.rem+': '+(Get-Short $f))
  }
  $dirs=$trees[$target][1]
  for($k=$dirs.Count-1;$k -ge 0;$k--){
   try{[IO.Directory]::Delete($dirs[$k])}catch{try{[IO.File]::SetAttributes($dirs[$k],'Directory');[IO.Directory]::Delete($dirs[$k])}catch{}}
   if(-not $i){$script:gone++};Show-Step ($T.rem+': '+(Get-Short $dirs[$k]))
  }
 }
 if(Test-Path -LiteralPath $target){$left+=$target}
}
# 034: comprobación final, mirando de nuevo el disco y el registro: se dice exactamente lo que no se pudo borrar.
$detail=New-Object 'Collections.Generic.List[string]'
foreach($target in @($folder)+$(if($wipe){@($known)}else{@()})){
 if(-not(Test-Path -LiteralPath $target)){continue}
 if($left -notcontains $target){$left+=$target}
 $found=(Get-Tree $target)[0];if(-not $found.Count){$detail.Add($target)}
 foreach($x in $found){$detail.Add($x.Substring(4))}
}
$script:gone=$script:total;if(-not $left.Count){Show-Step $T.done -force;$bar.Value=1000;$pc.Text='100 %';[Windows.Forms.Application]::DoEvents();Start-Sleep -Milliseconds 700}
$w.Close()
if($wipe){foreach($x in @('Desktop','Programs')){Remove-Item -LiteralPath (Join-Path ([Environment]::GetFolderPath($x)) 'Imaquina Print.lnk') -Force -ErrorAction SilentlyContinue};Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaPrint' -Recurse -Force -ErrorAction SilentlyContinue}
if($left -notcontains $folder){Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ImaquinaSlicer' -Recurse -Force -ErrorAction SilentlyContinue}
$text=if($detail.Count){$T.part+"`r`n`r`n"+((@($detail)|Select-Object -First 8) -join "`r`n")+$(if($detail.Count -gt 8){"`r`n"+($T.more -f ($detail.Count-8))}else{''})}else{$T.done+' '+$(if($wipe){$T.wiped+"`r`n"+$T.clean}else{$T.kept})}
[Windows.Forms.MessageBox]::Show($text,'Alebrije Slicer')|Out-Null
