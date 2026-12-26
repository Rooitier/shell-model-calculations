# Installs the shell-model interface with KSHELL and BIGSTICK on Windows 10 or 11.
# Everything goes into this one folder. No administrator rights, no restart, and no change to
# existing compilers, Python, conda or the PATH setting. One shortcut is added to the Start menu.
param([switch]$NoStart)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Install-ShellModel([bool]$start) {
  $repo = 'Rooitier/shell-model-calculations'
  $ref = if ($env:SHELL_MODEL_REF) { $env:SHELL_MODEL_REF } else { 'main' }
  $mamba = 'https://github.com/mamba-org/micromamba-releases/releases/download/2.10.0-1/micromamba-win-64.exe'
  $mambaSha = '6435d25936a58e4c23c83429f5e9d925405929725a10107aa2c6b38527eadb79'

  # Started from a download of the repository, or from the one-line command?
  $here = $PSScriptRoot
  if (-not $here -or -not (Test-Path "$here\interface\server.py")) {
    $here = if ($env:SHELL_MODEL_DIR) { $env:SHELL_MODEL_DIR } else { "$env:USERPROFILE\shell-model-calculations" }
    if ((Test-Path $here) -and -not (Test-Path "$here\interface\server.py") -and (Get-ChildItem -Force $here)) { throw "$here already exists and holds something else." }
    Write-Host "`n==> Downloading the interface to $here"
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
    New-Item -ItemType Directory -Force $tmp, $here | Out-Null
    Invoke-WebRequest -UseBasicParsing "https://github.com/$repo/archive/refs/heads/$ref.zip" -OutFile "$tmp\new.zip"
    Expand-Archive "$tmp\new.zip" "$tmp\new"
    $new = @(Get-ChildItem "$tmp\new")[0].FullName
    Copy-Item -Recurse -Force "$new\*" $here
  }

  $tools = "$here\tools"; $envDir = "$tools\env"; $log = "$tools\logs\packages.log"
  New-Item -ItemType Directory -Force "$tools\logs" | Out-Null
  if (-not (Test-Path "$envDir\.ready")) {
    Write-Host "`n==> Downloading a private compiler, OpenBLAS and Python (a few minutes on a normal connection)"
    Invoke-WebRequest -UseBasicParsing $mamba -OutFile "$tools\micromamba.exe"
    if ((Get-FileHash "$tools\micromamba.exe" -Algorithm SHA256).Hash -ne $mambaSha) { throw 'The package downloader does not match its published checksum.' }
    New-Item -ItemType Directory -Force "$tools\home" | Out-Null
    # a private home folder, so that nothing is written to the user's own .conda or .mamba
    $was = $env:USERPROFILE, $env:HOME, $env:APPDATA
    $env:USERPROFILE = $env:HOME = $env:APPDATA = "$tools\home"
    try {
      $packages = 'gfortran openblas python=3.12 m2-make m2-bash m2-coreutils m2-sed m2-grep m2-tar m2-gzip'
      $p = Start-Process "$tools\micromamba.exe" -Wait -PassThru -NoNewWindow -RedirectStandardOutput $log -RedirectStandardError "$tools\logs\packages-errors.log" `
        -ArgumentList "create -y --no-rc -r `"$tools\mamba`" -p `"$envDir`" --override-channels -c conda-forge $packages"
      $rc = $p.ExitCode
    } finally { $env:USERPROFILE, $env:HOME, $env:APPDATA = $was }
    if ($rc) { Get-Content $log, "$tools\logs\packages-errors.log" -Tail 20 | Write-Host; throw "The compiler could not be downloaded. Details: $log" }
    # two conda settings files hold this folder's path without quotes, which fails if it contains a space;
    # the build passes the same library path itself
    Get-ChildItem "$envDir\Library\lib\gcc" -Recurse -Filter conda.specs | Remove-Item
    $fstab = "$envDir\Library\etc\fstab"
    [IO.File]::WriteAllLines($fstab, [string[]](Get-Content $fstab | Where-Object { $_ -notmatch '/conda_bin' }))
    New-Item "$envDir\.ready" | Out-Null
  }

  # For this window only: the private tools first, and nothing from other installations
  $old = $env:PATH
  $env:PATH = "$envDir;$envDir\Library\bin;$envDir\Library\usr\bin;$env:SystemRoot\System32"
  $env:PYTHONUTF8 = '1'; $env:SHELL_MODEL_WINDOWS = '1'
  try { & "$envDir\Library\usr\bin\bash.exe" ("$here\install.sh" -replace '\\', '/') --no-start; $rc = $LASTEXITCODE }
  finally { $env:PATH = $old }
  if ($rc) { throw "See the messages above and the logs in $tools\logs." }

  $menu = [Environment]::GetFolderPath('Programs')
  $s = (New-Object -ComObject WScript.Shell).CreateShortcut("$menu\Shell Model Calculations.lnk")
  $s.TargetPath = "$here\Start Shell Model.bat"; $s.WorkingDirectory = $here; $s.Save()
  Write-Host "    Next time, open 'Shell Model Calculations' from the Start menu."
  if ($start) { & "$here\Start Shell Model.bat" }
}

try { Install-ShellModel (-not ($NoStart -or $env:SHELL_MODEL_NO_START)) }
catch { Write-Host "`nThe installation stopped: $_" -ForegroundColor Red; if ($PSScriptRoot) { exit 1 } }
