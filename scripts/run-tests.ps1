param(
    [string]$Python = "python"
)

Set-Location (Split-Path $PSScriptRoot -Parent)
& $Python -m pytest -q
exit $LASTEXITCODE

