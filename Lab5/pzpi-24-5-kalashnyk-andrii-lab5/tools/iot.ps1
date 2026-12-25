<#
.SYNOPSIS
  Команди для прошивки вимірювального вузла (папка iot).

.EXAMPLE
  .\tools\iot.ps1 setup   встановити PlatformIO у папку pio поруч із проєктом і створити secrets.h
  .\tools\iot.ps1 build   зібрати прошивку ESP32
  .\tools\iot.ps1 test    запустити тести логіки в Docker
  .\tools\iot.ps1 clean   видалити зібране
#>
param(
    [Parameter(Mandatory = $true, Position = 0)][ValidateSet('setup', 'build', 'test', 'clean')][string]$Command
)

$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$Iot     = Join-Path $Project 'iot'
$PioRoot = Join-Path (Split-Path -Parent $Project) 'pio'
$Venv    = Join-Path $PioRoot 'venv'
$Pio     = Join-Path $Venv 'Scripts\pio.exe'

# Лише для цього процесу: у назві профілю Windows є кирилиця, тому все тримаємо поза профілем
$env:PLATFORMIO_CORE_DIR = Join-Path $PioRoot 'core'
$env:PIP_CACHE_DIR       = Join-Path $PioRoot 'pip-cache'
$env:TEMP                = Join-Path $PioRoot 'tmp'
$env:TMP                 = $env:TEMP
$env:PYTHONUTF8          = '1'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false

function Assert-Success([string]$What) {
    if ($LASTEXITCODE -ne 0) { Write-Host "Помилка: $What (код $LASTEXITCODE)"; exit $LASTEXITCODE }
}

function Assert-Pio {
    if (-not (Test-Path $Pio)) { throw "PlatformIO не встановлено. Спочатку: .\tools\iot.ps1 setup" }
}

switch ($Command) {
    'setup' {
        New-Item -ItemType Directory -Force -Path $env:PLATFORMIO_CORE_DIR, $env:TEMP, $env:PIP_CACHE_DIR | Out-Null
        if (-not (Test-Path (Join-Path $Venv 'Scripts\python.exe'))) {
            py -3.10 -m venv $Venv
            Assert-Success 'створення віртуального середовища'
        }
        & (Join-Path $Venv 'Scripts\python.exe') -m pip install --disable-pip-version-check platformio
        Assert-Success 'встановлення PlatformIO'
        $secrets = Join-Path $Iot 'include\secrets.h'
        if (-not (Test-Path $secrets)) {
            Copy-Item (Join-Path $Iot 'include\secrets.example.h') $secrets
            Write-Host 'Створено iot\include\secrets.h — впишіть туди ключ вузла.'
        }
        & $Pio --version
    }
    'build' {
        Assert-Pio
        & $Pio run -d $Iot -e esp32
        Assert-Success 'збирання'
    }
    'test' {
        # Іменований том зберігає завантажене між запусками
        docker run --rm -v "${Iot}:/w" -w /w -v aquastar-pio:/cache `
            -e PIP_CACHE_DIR=/cache/pip -e PLATFORMIO_CORE_DIR=/cache/core -e PLATFORMIO_WORKSPACE_DIR=/cache/work `
            python:3.10 sh -c 'test -x /cache/venv/bin/pio || { python -m venv /cache/venv && /cache/venv/bin/pip install -q --disable-pip-version-check platformio; } && /cache/venv/bin/pio test -e native -v'
        Assert-Success 'тести'
    }
    'clean' {
        Assert-Pio
        & $Pio run -d $Iot -e esp32 -t clean
        Assert-Success 'очищення'
    }
}
