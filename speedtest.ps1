# ============================================
#  Быстрая оценка скорости интернета
#  speedtest.ps1
# ============================================

$SCRIPT = Join-Path $PSScriptRoot "internet_speedtest.py"

# Проверяем python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCmd) {
    python "$SCRIPT" @args
    exit $LASTEXITCODE
}

# Проверяем py (Windows Python Launcher)
$pyCmd = Get-Command py -ErrorAction SilentlyContinue
if ($pyCmd) {
    py "$SCRIPT" @args
    exit $LASTEXITCODE
}

# Python не найден
Write-Host ""
Write-Host "⚠️  Python не найден." -ForegroundColor Yellow
Write-Host ""
Write-Host "Для работы speedtest нужен Python 3.10+." -ForegroundColor Yellow
Write-Host ""
Write-Host "Варианты установки:" -ForegroundColor Yellow
Write-Host "  1. Microsoft Store:  winget install Python.Python.3.12" -ForegroundColor White
Write-Host "  2. Официальный сайт: https://www.python.org/downloads/" -ForegroundColor White
Write-Host ""
Write-Host "Или скачайте portable Python:" -ForegroundColor Yellow
Write-Host "  https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip" -ForegroundColor White
Write-Host ""
Read-Host "Нажмите Enter для выхода"
exit 1
