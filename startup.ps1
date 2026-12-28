# Makes the dormant part of Glide start with Windows.  startup.ps1 -Off takes it out again.
# Run it from an ordinary terminal: what the Claude app itself writes under AppData can be invisible to Windows.
param([switch]$Off)
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Glide dormant.lnk'
if ($Off) { if (Test-Path $link) { Remove-Item $link }; "Glide does not start with Windows any more"; return }
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$s.Arguments = '-m glide.dormant'
$s.WorkingDirectory = $PSScriptRoot
$s.IconLocation = (Join-Path $PSScriptRoot 'glide.ico') + ',0'
$s.Description = 'Waits for the phone while Glide is closed'
$s.Save()
"Made: $link"
Get-Item $link | Select-Object FullName, Length, LastWriteTime | Format-List
