# Activate venv and run the EcoRoot app (login UI)
$venv = Join-Path $PSScriptRoot ".venv\Scripts\Activate.ps1"
if (Test-Path $venv) {
    & $venv
} else {
    Write-Host "Virtual environment not found at $venv" -ForegroundColor Red
    exit 1
}

python ".\ecoroot_app.py"
