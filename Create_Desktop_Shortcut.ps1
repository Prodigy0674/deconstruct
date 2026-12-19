$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopDir "Deconstruct.lnk"
$VbsPath = Join-Path $ProjectDir "Deconstruct.vbs"
$IconPath = Join-Path $ProjectDir "static\deconstruct.ico"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "$env:SystemRoot\System32\wscript.exe"
$Shortcut.Arguments = "//nologo `"$VbsPath`""
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.IconLocation = $IconPath
$Shortcut.Description = "Deconstruct — Local AI Stem Separator & Multitrack Mixer"
$Shortcut.WindowStyle = 1
$Shortcut.Save()

Write-Host "Shortcut created on Desktop: $ShortcutPath"
