# ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
# Lichtblick connected to R2, live and read only (Windows). README.md: "R2 live".
#   powershell -ExecutionPolicy Bypass -File live.ps1 -Login pi@10.42.0.1 [-Key C:\path\to\key] [-Port 8765] [-HostKeyAlias name]
#   -HostKeyAlias: the name R2's host key is saved under in known_hosts, when its address changes (cable, DHCP)
param([Parameter(Mandatory = $true)][string]$Login, [string]$Key = '', [int]$Port = 8765, [string]$HostKeyAlias = '',
      [string]$Lichtblick = "$env:LOCALAPPDATA\Programs\lichtblick\Lichtblick.exe")
$pi = $Login.Split('@')[-1]
if (-not (Test-Connection $pi -Count 2 -Quiet)) {
    Write-Host "R2 does not answer at $pi. Is this computer on R2's WiFi (or on its cable)?" -ForegroundColor Red
    exit 1
}
# as base64: no quotes for PowerShell, ssh and the shell to fight over
$script = [IO.File]::ReadAllText("$PSScriptRoot\live_bridge.sh").Replace("`r`n", "`n")
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
$remote = "f=`$(mktemp) && echo $b64 | base64 -d > `$f && bash `$f $Port; rm -f `$f"
$opts = @('-tt', '-o', 'ExitOnForwardFailure=yes', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=5',
          '-L', "127.0.0.1:${Port}:127.0.0.1:$Port")
if ($Key) { $opts += @('-i', $Key) }
if ($HostKeyAlias) { $opts += @('-o', "HostKeyAlias=$HostKeyAlias") }
# Lichtblick opens once the bridge answers through the tunnel
$url = [Uri]::EscapeDataString("ws://localhost:$Port")
$wait = Start-Job -ArgumentList $Port, $Lichtblick, $url {
    param($port, $app, $url)
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep 1
        try {
            $c = New-Object Net.WebSockets.ClientWebSocket
            $c.Options.AddSubProtocol('foxglove.sdk.v1')
            if ($c.ConnectAsync("ws://127.0.0.1:$port", [Threading.CancellationToken]::None).Wait(3000) -and $c.State -eq 'Open') {
                $c.Dispose()
                if (Test-Path $app) { Start-Process $app "lichtblick://open?ds=foxglove-websocket&ds.url=$url" }
                return
            }
        } catch { }
    }
}
Write-Host "Connecting to R2 at $pi..." -ForegroundColor Cyan
if (-not (Test-Path $Lichtblick)) {
    Write-Host "Lichtblick is not at $Lichtblick. Open it by hand: Open connection > Foxglove WebSocket > ws://localhost:$Port"
}
& ssh @opts $Login $remote
Stop-Job $wait; Remove-Job $wait
Write-Host "Connection closed."
