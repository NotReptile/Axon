param([string]$Python = "python.exe")
$ErrorActionPreference = 'Stop'

# Point this at the Python installation with the desired CPU or CUDA PyTorch build.
$venv = Join-Path $PSScriptRoot '.venv'
$interpreter = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $interpreter)) {
    $base = (Get-Command $Python -CommandType Application).Source
    & uv venv --seed --system-site-packages --python $base $venv
    if ($LASTEXITCODE) { throw 'Could not create the local Python environment.' }
}
& $interpreter -m pip --require-virtualenv install --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements-probe.txt')
if ($LASTEXITCODE) { throw 'Could not install probe dependencies.' }
