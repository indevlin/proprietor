<#
.SYNOPSIS
    Build the application locally on Windows.
.DESCRIPTION
    Builds one executable with $env:PYTHON, else the active virtual
    environment, else python on PATH, and names it
    dist\<Name>-<version>-windows.exe. -Deps installs requirements-dev.txt
    into that Python first. WeasyPrint needs the GTK runtime (Pango, Cairo,
    GDK-PixBuf) on PATH.
.EXAMPLE
    .\scripts\build.ps1 -Deps
    .\scripts\build.ps1 -Clean
#>
[CmdletBinding()]
param([switch]$Clean, [switch]$Deps)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if ($env:PYTHON) { $py = $env:PYTHON }
elseif ($env:VIRTUAL_ENV) { $py = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe" }
else { $py = (Get-Command python -ErrorAction Stop).Source }

$version = (Get-Content version -Raw).Trim()
$name = (& $py -c "import sys; sys.path.insert(0, 'src'); from proprietor.identity import NAME; print(NAME)").Trim()
Write-Host "$name $version - building for Windows with $py"

if ($Clean) { Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue }
if ($Deps) { & $py -m pip install -r requirements-dev.txt }

$missing = (& $py -c "import importlib.util as u; print(' '.join(m for m in ['yaml','jinja2','markdown_it','mdit_py_plugins','PIL','weasyprint','PySide6','textual','rich','paramiko','PyInstaller'] if u.find_spec(m) is None))").Trim()
if ($missing) {
    Write-Host "$py is missing: $missing" -ForegroundColor Red
    Write-Host "  $py -m pip install -r requirements-dev.txt   (or rerun with -Deps)" -ForegroundColor Red
    throw "Missing Python packages."
}

& $py -c "import weasyprint" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "WeasyPrint needs the GTK runtime:" -ForegroundColor Red
    Write-Host "  install MSYS2, then: pacman -S mingw-w64-x86_64-pango mingw-w64-x86_64-gdk-pixbuf2" -ForegroundColor Red
    Write-Host "  and add C:\msys64\mingw64\bin to PATH" -ForegroundColor Red
    throw "Missing WeasyPrint native libraries."
}
if (-not (Test-Path "licenses\LGPL-3.0-only.txt")) { Write-Warning "licenses\LGPL-3.0-only.txt missing (needed before distributing)" }

& $py -m PyInstaller packaging\app.spec --noconfirm --clean --workpath build\pyinstaller --distpath dist
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$exe = "dist\$name.exe"
$tmp = Join-Path $env:TEMP "app-version.txt"
& $exe --version > $tmp 2>&1
$actual = (Get-Content $tmp -Raw).Trim()
if ($actual -notlike "*$version*") { throw "Smoke test: reported '$actual', expected $version" }
Write-Host "smoke test ok: $actual"
$named = "dist\$name-$version-windows.exe"
Move-Item -Force $exe $named
Write-Host "built $named"
