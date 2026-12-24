$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$root=$PSScriptRoot
$T=@{
es=@{name='Español';title='Instalar Alebrije Slicer - Integrado 32';busy='Ya hay una instalación de Alebrije Slicer en curso.';next='Continuar';back='Atrás';accept='Aceptar e instalar';scrollEnd='Desplázate hasta el final del aviso para poder aceptar.';
 lang="Elige tu idioma`nChoose your language`nChoisissez votre langue";installing='Instalando Alebrije Slicer';info='Se instala todo lo necesario desde este archivo, sin descargas: motor de laminado, perfiles, Python, componentes de Windows y modelos de inteligencia artificial.';
 close='Cierra Alebrije Slicer e Imaquina Monitor/Print para continuar.';open='Programa abierto';start='Iniciando la instalación…';done='Instalación terminada. Abriendo Alebrije Slicer…';fail='No se completó la instalación.';retry='Reintentar';logs='Ver registros';nologs='Todavía no hay registros de instalación.';wait='La instalación sigue en curso. Espera a que termine.';none='El proceso terminó antes de generar su resultado. Abre Ver registros.';launch='Abrir Alebrije Slicer';elapsed='La instalación tarda unos minutos. No cierres esta ventana.';
 stages=@('','Verificando los componentes incluidos','Preparando los componentes de Windows','Preparando Python','Copiando Alebrije Slicer','Instalando dependencias (puede tardar unos minutos)','Comprobando el programa con un laminado real','Creando accesos directos','Finalizando')};
en=@{name='English';title='Install Alebrije Slicer - Integrated 32';busy='An Alebrije Slicer installation is already in progress.';next='Continue';back='Back';accept='Accept and install';scrollEnd='Scroll to the end of the notice to be able to accept.';
 installing='Installing Alebrije Slicer';info='Everything needed is installed from this file, with no downloads: slicing engine, profiles, Python, Windows components and artificial intelligence models.';
 close='Close Alebrije Slicer and Imaquina Monitor/Print to continue.';open='Program open';start='Starting the installation…';done='Installation finished. Opening Alebrije Slicer…';fail='The installation was not completed.';retry='Try again';logs='View logs';nologs='There are no installation logs yet.';wait='The installation is still in progress. Wait for it to finish.';none='The process ended before producing its result. Open View logs.';launch='Open Alebrije Slicer';elapsed='The installation takes a few minutes. Do not close this window.';
 stages=@('','Verifying the included components','Preparing Windows components','Preparing Python','Copying Alebrije Slicer','Installing dependencies (it may take a few minutes)','Testing the program with a real slice','Creating shortcuts','Finishing')};
fr=@{name='Français';title='Installer Alebrije Slicer - Intégré 32';busy='Une installation d''Alebrije Slicer est déjà en cours.';next='Continuer';back='Retour';accept='Accepter et installer';scrollEnd='Faites défiler jusqu''à la fin de l''avis pour pouvoir accepter.';
 installing='Installation d''Alebrije Slicer';info='Tout le nécessaire est installé depuis ce fichier, sans téléchargement : moteur de tranchage, profils, Python, composants Windows et modèles d''intelligence artificielle.';
 close='Fermez Alebrije Slicer et Imaquina Monitor/Print pour continuer.';open='Programme ouvert';start='Démarrage de l''installation…';done='Installation terminée. Ouverture d''Alebrije Slicer…';fail='L''installation n''a pas abouti.';retry='Réessayer';logs='Voir les journaux';nologs='Aucun journal d''installation pour l''instant.';wait='L''installation est toujours en cours. Attendez la fin.';none='Le processus s''est terminé sans résultat. Ouvrez Voir les journaux.';launch='Ouvrir Alebrije Slicer';elapsed='L''installation prend quelques minutes. Ne fermez pas cette fenêtre.';
 stages=@('','Vérification des composants inclus','Préparation des composants Windows','Préparation de Python','Copie d''Alebrije Slicer','Installation des dépendances (quelques minutes)','Vérification du programme avec un tranchage réel','Création des raccourcis','Finalisation')}
}
# Mensajes del instalador que pueden llegar como error (el resto se muestra tal cual, con su registro).
$E=@{
'Este instalador requiere Windows x64.'=@('This installer requires Windows x64.','Cet installateur nécessite Windows x64.')
'El paquete esta incompleto.'=@('The package is incomplete.','Le paquet est incomplet.')
'Componente incompleto o alterado: '=@('Incomplete or altered component: ','Composant incomplet ou modifié : ')
'Reinicia Windows para terminar de preparar .NET y vuelve a ejecutar este instalador.'=@('Restart Windows to finish preparing .NET and run this installer again.','Redémarrez Windows pour terminer la préparation de .NET puis relancez cet installateur.')
'No se pudo preparar WebView2. Revisa los permisos de Windows.'=@('WebView2 could not be prepared. Check the Windows permissions.','Impossible de préparer WebView2. Vérifiez les autorisations de Windows.')
'No se pudo preparar Python. Desinstala Python 3.13 desde Aplicaciones de Windows y vuelve a ejecutar este instalador.'=@('Python could not be prepared. Uninstall Python 3.13 from Windows Apps and run this installer again.','Impossible de préparer Python. Désinstallez Python 3.13 depuis les Applications de Windows puis relancez cet installateur.')
'No hay espacio suficiente en el disco. Libera al menos 4 GB y vuelve a intentarlo.'=@('There is not enough disk space. Free at least 4 GB and try again.','Espace disque insuffisant. Libérez au moins 4 Go et réessayez.')
'Cierra Alebrije Slicer y Monitor/Print antes de instalar.'=@('Close Alebrije Slicer and Monitor/Print before installing.','Fermez Alebrije Slicer et Monitor/Print avant l''installation.')
'La comprobacion supero 180 segundos. Consulta el informe de comprobacion en Ver registros.'=@('The test exceeded 180 seconds. See the report in View logs.','La vérification a dépassé 180 secondes. Consultez le rapport dans Voir les journaux.')
'No se pudo completar un paso de instalacion.'=@('An installation step could not be completed.','Une étape de l''installation n''a pas abouti.')
'No se pudo preparar '=@('Could not prepare ','Impossible de préparer ')
'Codigo '=@('Code ','Code ')
'Registro: '=@('Log: ','Journal : ')
'Etapa: '=@('Stage: ','Étape : ')
}
$script:lang=@{es='es';fr='fr'}[[Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName];if(-not $script:lang){$script:lang='en'}
function L([string]$k){$T[$script:lang][$k]}
$created=$false
$installerMutex=New-Object Threading.Mutex($false,'Local\ImaquinaSlicerInstaller',[ref]$created)
if( -not $created){[Windows.Forms.MessageBox]::Show((L 'busy'),'Alebrije Slicer')|Out-Null;$installerMutex.Dispose();exit 1}
$legal=[IO.File]::ReadAllText((Join-Path $root 'aviso_legal.json'),[Text.Encoding]::UTF8)|ConvertFrom-Json
$base=Join-Path $env:LOCALAPPDATA 'Programs\ImaquinaSlicer'
$dataRoot=Join-Path $env:LOCALAPPDATA 'ImaquinaSlicer'
$fresh=-not(Test-Path -LiteralPath (Join-Path $base 'current.json'))
$acceptedAt=[int64]0

$dark=[Drawing.Color]::FromArgb(16,24,34);$box=[Drawing.Color]::FromArgb(23,43,55);$pink=[Drawing.Color]::FromArgb(229,25,130);$ink=[Drawing.Color]::FromArgb(237,242,247);$soft=[Drawing.Color]::FromArgb(163,186,198)
$form=New-Object Windows.Forms.Form
$form.ClientSize=New-Object Drawing.Size(760,590)
$form.StartPosition='CenterScreen';$form.FormBorderStyle='FixedDialog';$form.MaximizeBox=$false
$form.Font=New-Object Drawing.Font('Segoe UI',10);$form.BackColor=$dark;$form.ForeColor=$ink
function Boton($x,$y,$w,$main){$b=New-Object Windows.Forms.Button;$b.SetBounds($x,$y,$w,42);$b.FlatStyle='Flat';$b.FlatAppearance.BorderColor=$(if($main){$pink}else{[Drawing.Color]::FromArgb(60,90,105)});$b.BackColor=$(if($main){$pink}else{$box});$b.ForeColor=[Drawing.Color]::White;$b.Font=New-Object Drawing.Font('Segoe UI',10.5,[Drawing.FontStyle]::Bold);$b.Cursor='Hand';$b}
$logo=New-Object Windows.Forms.Label;$logo.Text='ALEBRIJE SLICER';$logo.Font=New-Object Drawing.Font('Segoe UI',22,[Drawing.FontStyle]::Bold);$logo.SetBounds(30,20,500,46);$form.Controls.Add($logo)
$line=New-Object Windows.Forms.Panel;$line.BackColor=$pink;$line.SetBounds(34,70,90,4);$form.Controls.Add($line)
$pages=@{};foreach($n in 'lang','terms','run'){$p=New-Object Windows.Forms.Panel;$p.SetBounds(0,84,760,506);$p.Visible=$false;$form.Controls.Add($p);$pages[$n]=$p}
# 1. Idioma
$q=New-Object Windows.Forms.Label;$q.Text=$T.es.lang;$q.Font=New-Object Drawing.Font('Segoe UI',15);$q.SetBounds(32,14,690,96);$pages.lang.Controls.Add($q)
$langButtons=@{};$y=128
foreach($l in 'es','en','fr'){$b=Boton 34 $y 690 $false;$b.Height=66;$b.Font=New-Object Drawing.Font('Segoe UI',16,[Drawing.FontStyle]::Bold);$b.Text=$T[$l].name;$b.Tag=$l;$b.Add_Click({param($s,$a)$script:lang=$s.Tag;Show-Page 'lang'});$pages.lang.Controls.Add($b);$langButtons[$l]=$b;$y+=80}
$langNext=Boton 524 440 200 $true;$langNext.Add_Click({Show-Page 'terms'});$pages.lang.Controls.Add($langNext)
# 2. Aviso
$tTitle=New-Object Windows.Forms.Label;$tTitle.Font=New-Object Drawing.Font('Segoe UI',15,[Drawing.FontStyle]::Bold);$tTitle.SetBounds(32,4,700,34);$pages.terms.Controls.Add($tTitle)
$tIntro=New-Object Windows.Forms.Label;$tIntro.ForeColor=$soft;$tIntro.SetBounds(34,40,690,24);$pages.terms.Controls.Add($tIntro)
$tBox=New-Object Windows.Forms.RichTextBox;$tBox.ReadOnly=$true;$tBox.BackColor=[Drawing.Color]::FromArgb(10,20,27);$tBox.ForeColor=[Drawing.Color]::FromArgb(205,220,228);$tBox.BorderStyle='None';$tBox.SetBounds(34,70,690,280);$pages.terms.Controls.Add($tBox)
$tCheck=New-Object Windows.Forms.CheckBox;$tCheck.SetBounds(36,382,690,44);$pages.terms.Controls.Add($tCheck)
$tBack=Boton 34 440 140 $false;$tBack.Add_Click({Show-Page 'lang'});$pages.terms.Controls.Add($tBack)
$tNext=Boton 524 440 200 $true;$tNext.Enabled=$false;$pages.terms.Controls.Add($tNext)
$tCheck.Add_CheckedChanged({$tNext.Enabled=$tCheck.Checked;$tNext.BackColor=$(if($tCheck.Checked){$pink}else{$box})})
$tHint=New-Object Windows.Forms.Label;$tHint.ForeColor=$pink;$tHint.SetBounds(36,356,690,20);$pages.terms.Controls.Add($tHint)
$tCheck.Enabled=$false
function Update-TermsScroll{if($tCheck.Enabled){return};if($tBox.TextLength -le 0){return};$end=$tBox.GetPositionFromCharIndex([Math]::Max(0,$tBox.TextLength-1));if($end.Y -ge 0 -and $end.Y -lt ($tBox.ClientSize.Height-2)){$tCheck.Enabled=$true;$tHint.Visible=$false}}
$scrollTimer=New-Object Windows.Forms.Timer;$scrollTimer.Interval=200
$scrollTimer.Add_Tick({Update-TermsScroll;if($tCheck.Enabled){$scrollTimer.Stop()}})
# 3. Instalación
$rTitle=New-Object Windows.Forms.Label;$rTitle.Font=New-Object Drawing.Font('Segoe UI',15,[Drawing.FontStyle]::Bold);$rTitle.SetBounds(32,14,700,34);$pages.run.Controls.Add($rTitle)
$rInfo=New-Object Windows.Forms.Label;$rInfo.ForeColor=$soft;$rInfo.SetBounds(34,56,690,52);$pages.run.Controls.Add($rInfo)
$status=New-Object Windows.Forms.Label;$status.SetBounds(34,130,690,200);$status.Font=New-Object Drawing.Font('Segoe UI',11);$pages.run.Controls.Add($status)
$bar=New-Object Windows.Forms.ProgressBar;$bar.SetBounds(34,340,690,22);$pages.run.Controls.Add($bar)
$logs=Boton 34 440 170 $false;$pages.run.Controls.Add($logs)
$install=Boton 504 440 220 $true;$install.Visible=$false;$pages.run.Controls.Add($install)
function Show-Page([string]$name){
 $scrollTimer.Stop();$form.Text=L 'title'
 foreach($l in $langButtons.Keys){$on=$l -eq $script:lang;$langButtons[$l].BackColor=$(if($on){[Drawing.Color]::FromArgb(54,22,43)}else{$box});$langButtons[$l].FlatAppearance.BorderColor=$(if($on){$pink}else{[Drawing.Color]::FromArgb(60,90,105)})}
 $langNext.Text=L 'next';$tBack.Text=L 'back';$tNext.Text=L 'accept';$logs.Text=L 'logs';$rTitle.Text=L 'installing';$rInfo.Text=L 'info'
 $d=$legal.($script:lang);$tTitle.Text=$d.title;$tIntro.Text=$d.intro;$tCheck.Text=$d.accept
 if($name -eq 'terms'){
  $tCheck.Checked=$false;$tNext.BackColor=$box;$tBox.Clear()
  foreach($s in $d.sections){$tBox.SelectionFont=New-Object Drawing.Font('Segoe UI',10.5,[Drawing.FontStyle]::Bold);$tBox.SelectionColor=[Drawing.Color]::White;$tBox.AppendText($s[0]+"`n");$tBox.SelectionFont=New-Object Drawing.Font('Segoe UI',10);$tBox.SelectionColor=$tBox.ForeColor;$tBox.AppendText($s[1]+"`n`n")}
  $tBox.SelectionStart=0;$tBox.ScrollToCaret();$tCheck.Enabled=$false;$tHint.Text=L 'scrollEnd';$tHint.Visible=$true;$scrollTimer.Start()
 }
 foreach($k in $pages.Keys){$pages[$k].Visible=($k -eq $name)}
}
function Localize([string]$text){
 if($script:lang -eq 'es'){return $text}
 $i=@{en=0;fr=1}[$script:lang];foreach($k in ($E.Keys|Sort-Object Length -Descending)){$text=$text.Replace($k,$E[$k][$i])};return $text
}
$logs.Add_Click({
 $folder=Join-Path $dataRoot 'registros'
 if(Test-Path -LiteralPath $folder){Start-Process explorer.exe -ArgumentList ('"'+$folder+'"')}else{[Windows.Forms.MessageBox]::Show((L 'nologs'),'Alebrije Slicer')|Out-Null}
})
$script:worker=$null;$script:complete=$false
function Save-Choice{
 # El programa abre ya en este idioma, con el aviso aceptado, y continúa por agregar las impresoras.
 [IO.Directory]::CreateDirectory($dataRoot)|Out-Null
 $value=[ordered]@{installId=[guid]::NewGuid().ToString('N');language=$script:lang;termsVersion=[int]$legal.version;acceptedAt=$script:acceptedAt;fresh=[bool]$fresh}|ConvertTo-Json
 [IO.File]::WriteAllText((Join-Path $dataRoot 'instalacion.json'),$value,(New-Object Text.UTF8Encoding($false)))
}
function Open-App{Start-Process -FilePath (Join-Path $base 'ImaquinaSlicer.exe');$form.Close()}
$timer=New-Object Windows.Forms.Timer;$timer.Interval=300
$timer.Add_Tick({
 try{
  if(Test-Path -LiteralPath (Join-Path $root 'stage.txt')){
   $text=[IO.File]::ReadAllText((Join-Path $root 'stage.txt'))
   if($text -match '^(\d+)/8'){$n=[int]$matches[1];$bar.Value=[Math]::Min(95,$n*11);$status.Text="$n/8 - "+(L 'stages')[$n]+"`n`n"+(L 'elapsed')}
  }
 }catch{}
 if($script:worker -and $script:worker.HasExited){
  $timer.Stop()
  $out=$script:stdout.GetAwaiter().GetResult();$err=$script:stderr.GetAwaiter().GetResult()
  $folder=Join-Path $dataRoot 'registros';[IO.Directory]::CreateDirectory($folder)|Out-Null
  [IO.File]::WriteAllText((Join-Path $folder 'ultima-salida-installer.log'),($out+"`r`n"+$err),[Text.Encoding]::UTF8)
  $result=if(Test-Path -LiteralPath (Join-Path $root 'result.txt')){[IO.File]::ReadAllText((Join-Path $root 'result.txt'))}else{L 'none'}
  if($script:worker.ExitCode -eq 0 -and $result -eq 'OK'){
   $bar.Value=100;$status.Text=L 'done';$install.Text=L 'launch';$install.Visible=$true;$script:complete=$true
   try{Save-Choice}catch{$status.Text=$_.Exception.Message}
   $form.Refresh();Start-Sleep -Milliseconds 900;try{Open-App}catch{$status.Text=$_.Exception.Message}
  }else{$status.Text=(L 'fail')+"`n`n"+(Localize $result);$install.Text=L 'retry';$install.Visible=$true;$install.Enabled=$true}
 }
})
function Start-Install{
 foreach($name in @('Local\ImaquinaSlicerDesktop','Local\ImaquinaPrintDesktop')){
  $created=$false;$m=New-Object Threading.Mutex($false,$name,[ref]$created);$m.Dispose()
  if( -not $created){[Windows.Forms.MessageBox]::Show((L 'close'),(L 'open'))|Out-Null;return}
 }
 $script:acceptedAt=[DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
 Show-Page 'run';$install.Visible=$false;$status.Text=L 'start';$bar.Value=1
 foreach($f in 'result.txt','stage.txt'){Remove-Item -LiteralPath (Join-Path $root $f) -ErrorAction SilentlyContinue}
 $info=New-Object Diagnostics.ProcessStartInfo
 $info.FileName=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
 $info.Arguments='-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "'+(Join-Path $root 'setup_worker.ps1')+'" -Root "'+$root+'"'
 $info.UseShellExecute=$false;$info.CreateNoWindow=$true;$info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
 try{
  $script:worker=[Diagnostics.Process]::Start($info)
  $script:stdout=$script:worker.StandardOutput.ReadToEndAsync();$script:stderr=$script:worker.StandardError.ReadToEndAsync();$timer.Start()
 }catch{$status.Text=(L 'fail')+' '+$_.Exception.Message;$install.Text=L 'retry';$install.Visible=$true}
}
$tNext.Add_Click({Start-Install})
$install.Add_Click({if($script:complete){Open-App}else{Start-Install}})
$form.Add_FormClosing({param($sender,$eventArgs)if($script:worker -and  -not $script:worker.HasExited){$eventArgs.Cancel=$true;[Windows.Forms.MessageBox]::Show((L 'wait'),'Alebrije Slicer')|Out-Null}})
Show-Page 'lang'
try{[Windows.Forms.Application]::Run($form)}finally{$timer.Dispose();$installerMutex.Dispose()}
