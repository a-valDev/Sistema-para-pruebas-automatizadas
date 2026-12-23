param([int]$Puerto = 8765)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Creando entorno virtual (Python 3.12 recomendado)..." -ForegroundColor Cyan
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    } else {
        throw "Instala Python 3.12 desde python.org y vuelve a ejecutar."
    }
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython)) { throw "No se pudo crear el entorno virtual." }
}
& $venvPython -c "import sys; assert sys.version_info[:2] == (3, 12), 'Se requiere Python 3.12 para esta entrega'"
if ($LASTEXITCODE -ne 0) { throw "Usa Python 3.12. Elimina solo el entorno .venv de esta aplicacion y vuelve a crearlo." }

$hash = (Get-FileHash -LiteralPath "requirements-lock.txt" -Algorithm SHA256).Hash
$marker = Join-Path $PSScriptRoot ".venv\qa-dependencies.sha256"
$installed = if (Test-Path -LiteralPath $marker) { Get-Content -LiteralPath $marker -Raw } else { "" }
if ($installed.Trim() -ne $hash) {
    Write-Host "Instalando dependencias de QA Workbench (requiere Internet una vez)..." -ForegroundColor Cyan
    & $venvPython -m pip --disable-pip-version-check --no-cache-dir install -r requirements-lock.txt
    if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias." }
    Set-Content -LiteralPath $marker -Value $hash
}
$env:PYTHONDONTWRITEBYTECODE = "1"
Write-Host ""
Write-Host "QA Workbench: http://127.0.0.1:$Puerto" -ForegroundColor Green
Write-Host "Abre esa URL en el navegador. Ctrl+C cierra el servidor y elimina la sesion."
& $venvPython -B -m backend --port $Puerto
if ($LASTEXITCODE -ne 0) { throw "El servidor no pudo iniciarse." }
