# Makes a "Student Management" shortcut with the logo on your Desktop.
$folder  = $PSScriptRoot
$desktop = [Environment]::GetFolderPath("Desktop")
$shell   = New-Object -ComObject WScript.Shell
$link    = $shell.CreateShortcut((Join-Path $desktop "Student Management.lnk"))
$link.TargetPath       = Join-Path $folder "start_app.bat"
$link.WorkingDirectory = $folder
$link.IconLocation     = (Join-Path $folder "logo.ico") + ",0"
$link.WindowStyle      = 7
$link.Description      = "Open the Student Management System"
$link.Save()
Write-Host "Done. Look for 'Student Management' on your Desktop."
