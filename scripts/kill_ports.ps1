# scripts/kill_ports.ps1
# Dọn dẹp an toàn và triệt để toàn bộ tiến trình đang chiếm dụng cổng 8000, 5173, 5174

$ports = @(8000, 5173, 5174)

# Uvicorn --reload chạy 2 tầng: tiến trình giám sát + tiến trình con "spawn_main(parent_pid=...)" giữ cổng.
# Windows không tắt tiến trình con khi tiến trình giám sát chết, nên con thành mồ côi và vẫn chiếm cổng
# (netstat vẫn ghi PID của tiến trình giám sát đã chết). Tìm và tắt các tiến trình con này trước.
try {
    $ownerPids = @()
    $ownerPids += netstat -ano | Select-String ":($($ports -join '|'))\s+.*LISTENING\s+(\d+)" | ForEach-Object { [int]$_.Matches.Groups[2].Value }
    $ownerPids += Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*uvicorn*main:app*" } | ForEach-Object { [int]$_.ProcessId }
    $ownerPids = $ownerPids | Where-Object { $_ -gt 4 } | Select-Object -Unique
    if ($ownerPids) {
        Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue | ForEach-Object {
            if ($_.CommandLine -match "spawn_main\(parent_pid=(\d+)" -and $ownerPids -contains [int]$Matches[1]) {
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            }
        }
    }
} catch {}

foreach ($port in $ports) {
    try {
        $conns = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        if ($conns) {
            $pids = $conns | Where-Object { $_.OwningProcess -gt 4 } | Select-Object -ExpandProperty OwningProcess -Unique
            foreach ($processId in $pids) {
                Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}

    # Dự phòng bằng netstat
    try {
        $lines = netstat -ano | Select-String ":$port\s+.*LISTENING\s+(\d+)"
        foreach ($line in $lines) {
            if ($line.Matches.Groups[1].Value) {
                $pidNum = [int]$line.Matches.Groups[1].Value
                if ($pidNum -gt 4) {
                    Stop-Process -Id $pidNum -Force -ErrorAction SilentlyContinue
                }
            }
        }
    } catch {}
}

# Dọn dẹp triệt để bất kỳ tiến trình uvicorn / python chạy ngầm cũ của self-tts
try {
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.CommandLine -like "*uvicorn*main:app*" -or
        ($_.Name -eq "python.exe" -and $_.CommandLine -like "*self-tts*backend*")
    } | ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
} catch {}

# Chờ 800ms để hệ thống giải phóng socket TCP khỏi TIME_WAIT và Mutex
Start-Sleep -Milliseconds 800

