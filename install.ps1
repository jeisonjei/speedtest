# ============================================
#  Установка speedtest
#  Скачивает файлы и копирует в ~/.speedtest
# ============================================

param(
    [switch]$Uninstall
)

$INSTALL_DIR = Join-Path $env:USERPROFILE ".speedtest"
$SCRIPT_NAME = "speedtest.ps1"
$PYTHON_SCRIPT = "internet_speedtest.py"
$RAW_BASE = "https://raw.githubusercontent.com/jeisonjei/speedtest/master"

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

# Скачиваем файлы из репозитория
Write-Host "`n📦 Скачивание файлов..." -ForegroundColor Gray
New-Item -ItemType Directory -Path $INSTALL_DIR -Force | Out-Null

$dstPs1 = Join-Path $INSTALL_DIR $SCRIPT_NAME
$dstPy = Join-Path $INSTALL_DIR $PYTHON_SCRIPT

try {
    Invoke-WebRequest -Uri "$RAW_BASE/$SCRIPT_NAME" -OutFile $dstPs1 -UseBasicParsing
    Write-Status "$SCRIPT_NAME скачан"
} catch {
    Write-Host "`n❌ Не удалось скачать $SCRIPT_NAME" -ForegroundColor Red
    Write-Host "   $_" -ForegroundColor Red
    exit 1
}

try {
    Invoke-WebRequest -Uri "$RAW_BASE/$PYTHON_SCRIPT" -OutFile $dstPy -UseBasicParsing
    Write-Status "$PYTHON_SCRIPT скачан"
} catch {
    Write-Host "`n❌ Не удалось скачать $PYTHON_SCRIPT" -ForegroundColor Red
    Write-Host "   $_" -ForegroundColor Red
    exit 1
}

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

# speedtest-monitor — мониторинг скорости (каждые 5 мин)
function speedtest-monitor {
    & "$INSTALL_DIR\$MONITOR_NAME" @args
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
