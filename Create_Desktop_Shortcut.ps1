$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopDir "Deconstruct.lnk"
$TargetBat = Join-Path $ProjectDir "Deconstruct.bat"
$IconPath = Join-Path $ProjectDir "static\deconstruct.ico"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetBat
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.IconLocation = $IconPath
$Shortcut.Description = "Deconstruct — Local AI Stem Separator & Multitrack Mixer"
$Shortcut.WindowStyle = 7
$Shortcut.Save()

Write-Host "Shortcut created on Desktop: $ShortcutPath"
