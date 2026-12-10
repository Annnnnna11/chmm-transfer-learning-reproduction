$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:MPLCONFIGDIR = Join-Path $PSScriptRoot '.mpl-cache'
if (!(Test-Path '.venv\Scripts\python.exe')) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
$python = '.venv\Scripts\python.exe'
& $python -m pip install --only-binary=:all: -r requirements.txt
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python -m unittest discover -s tests -v
exit $LASTEXITCODE
