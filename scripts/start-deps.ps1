$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)

$containers = docker ps -a --format "{{.Names}}"
if (($containers -contains "mall-mongo") -and ($containers -contains "mall-rabbit")) {
    Write-Host "Starting existing containers..."
    docker start mall-mongo mall-rabbit | Out-Null
} else {
    Write-Host "Creating containers with docker compose..."
    docker compose up -d
}

Write-Host "Waiting for RabbitMQ..."
for ($i = 0; $i -lt 30; $i++) {
    docker exec mall-rabbit rabbitmq-diagnostics -q ping 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 2
}

# Idempotent: only add user/vhost when missing.
$users = docker exec mall-rabbit rabbitmqctl list_users --silent 2>$null
if (($users -split "`n" | ForEach-Object { $_.Trim() }) -notcontains "mall") {
    docker exec mall-rabbit rabbitmqctl add_user mall mall 2>$null | Out-Null
}
$vhosts = docker exec mall-rabbit rabbitmqctl list_vhosts --silent 2>$null
if (($vhosts -split "`n" | ForEach-Object { $_.Trim() }) -notcontains "/mall") {
    docker exec mall-rabbit rabbitmqctl add_vhost /mall 2>$null | Out-Null
}
docker exec mall-rabbit rabbitmqctl set_permissions -p /mall mall ".*" ".*" ".*" | Out-Null

Write-Host "MongoDB (27017) and RabbitMQ (5672/15672) are ready."
