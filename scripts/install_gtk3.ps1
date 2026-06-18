$installerUrl = "https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases/download/2022-01-04/gtk3-runtime-3.24.31-2022-01-04-ts-win64.exe"
$projectRoot = Resolve-Path "$PSScriptRoot\.."
$destPath = "$projectRoot\gtk3-runtime-installer.exe"
$systemInstallDir = "C:\Program Files\GTK3-Runtime Win64"

if (Test-Path "$systemInstallDir\bin") {
    Write-Host "GTK3 Runtime is already installed system-wide at $systemInstallDir"
    exit 0
}

Write-Host "Downloading GTK3 Runtime installer from $installerUrl ..."
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $installerUrl -OutFile $destPath

Write-Host "Triggering system-wide installation (will prompt for Admin/UAC)..."
# Start process with elevated privileges (-Verb RunAs) to install silently system-wide
try {
    $process = Start-Process -FilePath $destPath -ArgumentList "/S" -Verb RunAs -Wait -PassThru
    Write-Host "Elevated installer finished."
} catch {
    Write-Error "Failed to start installer with admin privileges: $_"
}

# Remove installer
if (Test-Path $destPath) {
    Remove-Item $destPath -Force
    Write-Host "Installer file cleaned up."
}

if (Test-Path "$systemInstallDir\bin") {
    Write-Host "GTK3 Runtime successfully installed system-wide at $systemInstallDir!"
    exit 0
} else {
    Write-Error "GTK3 Runtime installation failed or was cancelled by the user."
    exit 1
}
