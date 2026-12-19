$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopDir "Deconstruct.lnk"
$PythonwPath = Join-Path $ProjectDir ".venv\Scripts\pythonw.exe"
$LaunchScript = Join-Path $ProjectDir "launch.py"
$IconPath = Join-Path $ProjectDir "static\deconstruct_v2.ico"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $PythonwPath
$Shortcut.Arguments = "`"$LaunchScript`""
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.IconLocation = $IconPath
$Shortcut.Description = "Deconstruct — Local AI Stem Separator & Multitrack Mixer"
$Shortcut.WindowStyle = 1
$Shortcut.Save()

Write-Host "Shortcut created on Desktop: $ShortcutPath"
