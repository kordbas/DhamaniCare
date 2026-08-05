param(
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

$venvPython = Join-Path $repoRoot ".venv/Scripts/python.exe"

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment..."
    py -3 -m venv .venv
}

if (-not $SkipInstall) {
    Write-Host "Installing requirements..."
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r requirements.txt
}

if (Test-Path (Join-Path $repoRoot ".env.example")) {
    if (-not (Test-Path (Join-Path $repoRoot ".env"))) {
        Copy-Item (Join-Path $repoRoot ".env.example") (Join-Path $repoRoot ".env")
    }
}

Write-Host "Generating synthetic data..."
& $venvPython scripts/generate_synthetic_data.py --seed 20260805

Write-Host "Ingesting knowledge base..."
& $venvPython scripts/ingest_knowledge_base.py

Write-Host "Starting Streamlit app..."
& $venvPython -m streamlit run app.py
