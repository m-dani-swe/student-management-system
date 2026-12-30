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

# A second shortcut that shares the app with other computers on the school network
$net = $shell.CreateShortcut((Join-Path $desktop "Student Management (Network).lnk"))
$net.TargetPath       = Join-Path $folder "start_network.bat"
$net.WorkingDirectory = $folder
$net.IconLocation     = (Join-Path $folder "logo.ico") + ",0"
$net.WindowStyle      = 7
$net.Description      = "Run the Student Management System for the whole school network"
$net.Save()

Write-Host "Done. Look for the two Student Management shortcuts on your Desktop."
