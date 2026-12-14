$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$backendPath = Join-Path $projectRoot "backend"
$venvPath = Join-Path $backendPath ".venv"
$pythonPath = Join-Path $venvPath "Scripts\python.exe"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker was not found. Install Docker Desktop to start PostgreSQL."
}

Push-Location $projectRoot
try {
    & docker compose up -d db
    if ($LASTEXITCODE -ne 0) {
        throw "Could not start PostgreSQL. Make sure Docker Desktop is running."
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $pythonPath)) {
    & python -m venv $venvPath
    if ($LASTEXITCODE -ne 0) {
        throw "Could not create the backend virtual environment."
    }
}

& $pythonPath -m pip install -r (Join-Path $backendPath "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Could not install backend requirements."
}

Push-Location $backendPath
try {
    & $pythonPath -m uvicorn app.main:app --reload
    if ($LASTEXITCODE -ne 0) {
        throw "The backend server stopped with an error."
    }
}
finally {
    Pop-Location
}
