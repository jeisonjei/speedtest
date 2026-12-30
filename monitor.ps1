# ============================================
#  Мониторинг скорости интернета
#  Запускает speedtest каждые 5 минут
#  Лог: ~/.speedtest/monitor.log
#  Порог падения: 70% от среднего
#  Подтверждение: 30 минут (6 проверок)
# ============================================

param(
    [int]$IntervalMinutes = 5,
    [int]$DropThresholdPercent = 70,
    [int]$RecoveryMinutes = 30,
    [switch]$Stop
)

$INSTALL_DIR = Join-Path $env:USERPROFILE ".speedtest"
$LOG_FILE = Join-Path $INSTALL_DIR "monitor.log"
$WINDOW_SIZE = 12  # окно из 12 проверок = 1 час для расчёта среднего
$RECOVERY_CHECKS = $RecoveryMinutes / $IntervalMinutes  # 6 проверок = 30 минут

# CSV-заголовок
$CSV_HEADER = "timestamp,download_mbps,upload_mbps,ping_ms"

# История результатов
$history = @()

function Write-Log($msg, $color = "White") {
    $line = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $msg"
    Write-Host $line -ForegroundColor $color
    Add-Content -Path $LOG_FILE -Value $line -Encoding UTF8
}

function Write-CsvHeader {
    if (-not (Test-Path $LOG_FILE)) {
        Set-Content -Path $LOG_FILE -Value $CSV_HEADER -Encoding UTF8
    }
}

function Get-AverageSpeed {
    param($data)
    if ($data.Count -eq 0) { return $null }
    $sum = 0
    foreach ($d in $data) { $sum += $d }
    return $sum / $data.Count
}

function Test-Speedtest {
    try {
        $output = & "$INSTALL_DIR\speedtest.ps1" --json 2>&1 | Out-String
        # Парсим JSON
        $json = $output | Where-Object { $_ -match '^\s*\{.*\}\s*$' } | ConvertFrom-Json
        if ($json -and $json.download_mbps -ne $null) {
            return @{
                Download = [double]$json.download_mbps
                Upload = [double]$json.upload_mbps
                Ping = [double]$json.ping_ms
                Raw = $json
            }
        }
        Write-Log "  Ошибка парсинга JSON: $output" "Red"
        return $null
    } catch {
        Write-Log "Ошибка запуска speedtest: $_" "Red"
        return $null
    }
}

function Check-Speed-Drop {
    param(
        [double]$CurrentSpeed,
        [double]$AverageSpeed
    )
    if ($AverageSpeed -eq 0 -or $null -eq $AverageSpeed) { return $false }
    $dropPercent = (($AverageSpeed - $CurrentSpeed) / $AverageSpeed) * 100
    return $dropPercent -ge $DropThresholdPercent
}

# Остановка мониторинга
if ($Stop) {
    $pidFile = Join-Path $INSTALL_DIR "monitor.pid"
    if (Test-Path $pidFile) {
        $pid = Get-Content $pidFile
        try {
            Stop-Process -Id $pid -Force -ErrorAction Stop
            Remove-Item $pidFile -Force
            Write-Log "Мониторинг остановлен" "Yellow"
        } catch {
            Write-Log "Процесс мониторинга не найден" "Yellow"
        }
    }
    exit 0
}

# Проверка, не запущен ли уже
$pidFile = Join-Path $INSTALL_DIR "monitor.pid"
if (Test-Path $pidFile) {
    $existingPid = Get-Content $pidFile
    if (Get-Process -Id $existingPid -ErrorAction SilentlyContinue) {
        Write-Log "Мониторинг уже запущен (PID $existingPid)" "Yellow"
        Write-Log "Остановите: speedtest-monitor -Stop" "Yellow"
        exit 0
    }
    Remove-Item $pidFile -Force
}

# Сохраняем PID
$pid | Out-File -FilePath $pidFile -Encoding ASCII -Force

Write-CsvHeader
Write-Log "=== Мониторинг скорости запущен ===" "Green"
Write-Log "  Интервал: $IntervalMinutes мин"
Write-Log "  Порог падения: $DropThresholdPercent%"
Write-Log "  Подтверждение: $RecoveryMinutes мин ($RECOVERY_CHECKS проверок)"
Write-Log "  Лог: $LOG_FILE"
Write-Log "  Остановить: speedtest-monitor -Stop"
Write-Log ""

$dropDetected = $false
$dropStartTime = $null
$consecutiveDrops = 0

# Главный цикл
while ($true) {
    Write-Log "Проверка..." "Gray"
    $result = Test-Speedtest
    
    if ($null -ne $result -and $null -ne $result.Download) {
        $now = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
        $line = "$($now),$($result.Download),$($result.Upload),$($result.Ping)"
        Add-Content -Path $LOG_FILE -Value $line -Encoding UTF8
        
        $history += @{
            Time = $now
            Download = $result.Download
            Upload = $result.Upload
            Ping = $result.Ping
        }
        
        # Ограничиваем окно
        if ($history.Count -gt $WINDOW_SIZE) {
            $history = $history[-$WINDOW_SIZE..($history.Count - 1)]
        }
        
        # Расчёт среднего
        $speeds = $history | ForEach-Object { $_.Download }
        $avg = Get-AverageSpeed $speeds
        
        $status = "OK"
        $statusColor = "Green"
        
        if ($null -ne $avg -and $avg -gt 0) {
            if ($dropDetected) {
                # Проверяем восстановление
                if (Check-Speed-Drop $result.Download $avg) {
                    $consecutiveDrops++
                    if ($consecutiveDrops -ge $RECOVERY_CHECKS) {
                        # Скорость не восстановилась за 30 минут
                        Write-Log "" "Red"
                        Write-Log "⚠️  ПАДЕНИЕ СКОРОСТИ ПОДТВЕРЖДЕНО" "Red"
                        Write-Log "  Время падения: $dropStartTime" "Red"
                        Write-Log "  Было в среднем: $([math]::Round($avg, 1)) Мбит/с" "Red"
                        Write-Log "  Стало: $([math]::Round($result.Download, 1)) Мбит/с" "Red"
                        Write-Log "  Падение: $([math]::Round((($avg - $result.Download) / $avg) * 100, 1))%" "Red"
                        Write-Log "  Не восстановилось за $RecoveryMinutes минут" "Red"
                        Write-Log "" "Red"
                        Write-Log "Возможные причины:" "Yellow"
                        Write-Log "  - Перегрев роутера" "Yellow"
                        Write-Log "  - Проблемы провайдера" "Yellow"
                        Write-Log "  - Помехи Wi-Fi" "Yellow"
                        Write-Log "  - Переполнение буфера роутера" "Yellow"
                        Write-Log "" "Yellow"
                        Write-Log "Рекомендации:" "Cyan"
                        Write-Log "  1. Перезагрузить роутер" "Cyan"
                        Write-Log "  2. Проверить температуру роутера" "Cyan"
                        Write-Log "  3. Попробовать проводное подключение" "Cyan"
                        Write-Log "  4. Обратиться к провайдеру" "Cyan"
                        Write-Log "" "Cyan"
                        Write-Log "Полный лог: $LOG_FILE" "White"
                        Write-Log "" "White"
                        
                        # Сбрасываем, но не показываем снова в этом цикле
                        $dropDetected = $false
                        $consecutiveDrops = 0
                    } else {
                        $status = "DROP"
                        $statusColor = "Red"
                        $msg = "  ↓ Падение! $([math]::Round($result.Download, 1)) vs ср. $([math]::Round($avg, 1)) Мбит/с ($consecutiveDrops/$RECOVERY_CHECKS)"
                        Write-Log $msg "Red"
                    }
                } else {
                    # Скорость восстановилась
                    if ($consecutiveDrops -gt 0) {
                        Write-Log "  ↑ Скорость восстановилась до $([math]::Round($result.Download, 1)) Мбит/с" "Green"
                    }
                    $dropDetected = $false
                    $consecutiveDrops = 0
                    $status = "OK"
                    $statusColor = "Green"
                }
            } else {
                # Проверяем падение
                if (Check-Speed-Drop $result.Download $avg) {
                    $dropDetected = $true
                    $dropStartTime = $now
                    $consecutiveDrops = 1
                    $status = "DROP!"
                    $statusColor = "Red"
                    $msg = "  ↓ Обнаружено падение! $([math]::Round($result.Download, 1)) vs ср. $([math]::Round($avg, 1)) Мбит/с"
                    Write-Log $msg "Red"
                    Write-Log "  Ожидание восстановления ($RecoveryMinutes мин)..." "Yellow"
                } else {
                    $status = "OK"
                    $statusColor = "Green"
                }
            }
        }
        
        $speedColor = if ($result.Download -ge 10) { "Green" } elseif ($result.Download -ge 3) { "Yellow" } else { "Red" }
        Write-Log "  Статус: $status | Загрузка: $([math]::Round($result.Download, 1)) Мбит/с | Отдача: $([math]::Round($result.Upload, 1)) Мбит/с | Пинг: $([math]::Round($result.Ping, 0)) мс" $statusColor
    } else {
        Write-Log "  Ошибка: speedtest не ответил" "Red"
    }
    
    Start-Sleep -Seconds ($IntervalMinutes * 60)
}
