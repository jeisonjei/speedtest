# ============================================
#  Установка speedtest
#  Копирует файлы в ~/.speedtest и настраивает alias
# ============================================

param(
    [switch]$Uninstall
)

$INSTALL_DIR = Join-Path $env:USERPROFILE ".speedtest"
$SCRIPT_NAME = "speedtest.ps1"
$PYTHON_SCRIPT = "internet_speedtest.py"

function Write-Status($msg, $color = "Green") {
    Write-Host "  $msg" -ForegroundColor $color
}

function Get-Profile {
    return $PROFILE.CurrentUserCurrentHost
}

if ($Uninstall) {
    Write-Host "`n🗑  Удаление speedtest..." -ForegroundColor Yellow

    $profile = Get-Profile
    if (Test-Path $profile) {
        $content = Get-Content $profile -Raw
        if ($content -match "# speedtest") {
            $newContent = $content -replace "(?s)# speedtest.*?(?=\n\n|\Z)", ""
            Set-Content $profile -Value $newContent -NoNewline
            Write-Status "Alias удалён из профиля"
        } else {
            Write-Status "Alias не найден в профиле" "Yellow"
        }
    }

    if (Test-Path $INSTALL_DIR) {
        Remove-Item $INSTALL_DIR -Recurse -Force
        Write-Status "Папка $INSTALL_DIR удалена"
    }

    Write-Host "`n✅ speedtest удалён. Перезапустите терминал." -ForegroundColor Green
    exit 0
}

Write-Host "`n⚡ Установка speedtest..." -ForegroundColor Cyan

# Копируем файлы
Write-Host "`n📦 Копирование файлов..." -ForegroundColor Gray
New-Item -ItemType Directory -Path $INSTALL_DIR -Force | Out-Null

$srcPs1 = Join-Path $PSScriptRoot $SCRIPT_NAME
$srcPy = Join-Path $PSScriptRoot $PYTHON_SCRIPT

if (-not (Test-Path $srcPs1)) {
    Write-Host "`n❌ Не найден: $srcPs1" -ForegroundColor Red
    Write-Host "   Запустите этот скрипт из папки speedtest" -ForegroundColor Red
    exit 1
}
Copy-Item $srcPs1 (Join-Path $INSTALL_DIR $SCRIPT_NAME) -Force

if (Test-Path $srcPy) {
    Copy-Item $srcPy (Join-Path $INSTALL_DIR $PYTHON_SCRIPT) -Force
    Write-Status "$PYTHON_SCRIPT скопирован"
}

Write-Status "$SCRIPT_NAME скопирован в $INSTALL_DIR"

# Настраиваем alias в профиле PowerShell
$profile = Get-Profile
$profileDir = Split-Path $profile -Parent
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
}

$aliasBlock = @"

# speedtest — быстрая оценка скорости интернета
function speedtest {
    & "$INSTALL_DIR\$SCRIPT_NAME" @args
}
"@

if (Test-Path $profile) {
    $content = Get-Content $profile -Raw
    if ($content -match "# speedtest") {
        Write-Host "`n⚠️  speedtest уже установлен" -ForegroundColor Yellow
        Write-Status "Alias уже есть в профиле"
    } else {
        Add-Content $profile -Value $aliasBlock
        Write-Host "`n✅ Alias 'speedtest' добавлен в профиль" -ForegroundColor Green
        Write-Status "$profile"
    }
} else {
    Set-Content $profile -Value $aliasBlock
    Write-Host "`n✅ Создан профиль и добавлен alias" -ForegroundColor Green
    Write-Status "$profile"
}

# Итог
Write-Host "`n──────────────────────────────────────────────" -ForegroundColor DarkGray
Write-Host "  ✅ speedtest установлен!" -ForegroundColor Green
Write-Host ""
Write-Host "  Запуск:" -ForegroundColor White
Write-Host "    speedtest" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Файлы в:" -ForegroundColor White
Write-Host "    $INSTALL_DIR" -ForegroundColor DarkGray
Write-Host ""
Write-Host "  Чтобы удалить:" -ForegroundColor White
Write-Host "    powershell -File install.ps1 -Uninstall" -ForegroundColor DarkGray
Write-Host "──────────────────────────────────────────────" -ForegroundColor DarkGray
Write-Host ""
Write-Host "  🚀 Перезапустите терминал и попробуйте:" -ForegroundColor Yellow
Write-Host "     speedtest" -ForegroundColor Cyan
Write-Host ""
