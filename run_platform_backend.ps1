param(
    [ValidateSet('local', 'server')]
    [string]$Environment = 'local'
)

$projectRoot = $PSScriptRoot
$envFile = Join-Path $projectRoot ".env.$Environment"
if (-not (Test-Path -LiteralPath $envFile)) {
    throw "Environment file not found: $envFile. Copy .env.$Environment.example to .env.$Environment first."
}

$env:ENV_FILE = $envFile
Set-Location $projectRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m uvicorn app.main:app --app-dir backend --host $(if ($Environment -eq 'local') { '127.0.0.1' } else { '0.0.0.0' }) --port 8080
