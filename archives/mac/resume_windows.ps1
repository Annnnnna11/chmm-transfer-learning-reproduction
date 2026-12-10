param(
    [string]$TotalHours,
    [string]$ComputeDeadline,
    [int]$BlasThreads = 1
)
$ErrorActionPreference = 'Stop'
if ($TotalHours -and $ComputeDeadline) { throw 'Specify a total budget OR a compute deadline.' }
if ($BlasThreads -lt 1) { throw 'BlasThreads must be positive.' }
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:MPLCONFIGDIR = Join-Path $PSScriptRoot '.mpl-cache'
$env:OPENBLAS_NUM_THREADS = "$BlasThreads"
$env:OMP_NUM_THREADS = "$BlasThreads"
$env:MKL_NUM_THREADS = "$BlasThreads"
$arguments = @('-m', 'chmm_repro.formal', '--bootstrap-finished')
if ($TotalHours) { $arguments += @('--new-total-hours', $TotalHours) }
if ($ComputeDeadline) { $arguments += @('--new-compute-deadline', $ComputeDeadline) }
& '.venv\Scripts\python.exe' @arguments
exit $LASTEXITCODE
