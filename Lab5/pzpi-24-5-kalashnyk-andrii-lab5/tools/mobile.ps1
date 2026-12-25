<#
.SYNOPSIS
  Команди для мобільного клієнта (папка mobile).

.EXAMPLE
  .\tools\mobile.ps1 setup      завантажити JDK, Android SDK, Gradle і scrcpy в папку android поруч із проєктом
  .\tools\mobile.ps1 licenses   прочитати й прийняти ліцензію Android SDK, потім завантажити пакети SDK
  .\tools\mobile.ps1 test       модульні тести
  .\tools\mobile.ps1 build      зібрати APK
  .\tools\mobile.ps1 install    встановити застосунок на під'єднаний телефон
  .\tools\mobile.ps1 screen     показати екран телефона на комп'ютері
  .\tools\mobile.ps1 clean      видалити зібране
#>
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('setup', 'licenses', 'test', 'build', 'install', 'screen', 'clean')][string]$Command
)

$ErrorActionPreference = 'Stop'
$Project     = Split-Path -Parent $PSScriptRoot
$Mobile      = Join-Path $Project 'mobile'
$AndroidRoot = Join-Path (Split-Path -Parent $Project) 'android'
$Jdk         = Join-Path $AndroidRoot 'jdk'
$Sdk         = Join-Path $AndroidRoot 'sdk'
$GradleDist  = Join-Path $AndroidRoot 'gradle-dist'
$ScrcpyDir   = Join-Path $AndroidRoot 'scrcpy'
$AndroidCli  = Join-Path $Sdk 'cmdline-tools\latest\bin\android.exe'
$Gradle      = Join-Path $GradleDist 'bin\gradle.bat'
$Adb         = Join-Path $Sdk 'platform-tools\adb.exe'
$Apk         = Join-Path $Mobile 'app\build\outputs\apk\debug\app-debug.apk'

# Лише для цього процесу: у назві профілю Windows є кирилиця, тому все тримаємо поза профілем
$env:JAVA_HOME         = $Jdk
$env:ANDROID_HOME      = $Sdk
$env:ANDROID_USER_HOME = Join-Path $AndroidRoot 'user'
$env:GRADLE_USER_HOME  = Join-Path $AndroidRoot 'gradle-home'
$env:TEMP              = Join-Path $AndroidRoot 'tmp'
$env:TMP               = $env:TEMP
$env:PATH              = "$Jdk\bin;$env:PATH"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false

# Пакети SDK мають відповідати compileSdk і buildToolsVersion у mobile/app/build.gradle.kts
$SdkPackages = @('platform-tools', 'platforms/android-37.0', 'build-tools/36.0.0')

# Завантаження: адреса, контрольна сума, папка призначення, папка всередині архіву
$Downloads = @(
    @{ Name = 'JDK 21 (Eclipse Temurin)'; Algorithm = 'SHA256'; Target = $Jdk; Inner = 'jdk-*'
       Url  = 'https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_windows_hotspot_21.0.13.1_2.zip'
       Hash = 'bbebea1469996b276683c9299c227b294f85c847039c82633218186a4ad4fbf2' }
    @{ Name = 'Android command-line tools'; Algorithm = 'SHA1'; Target = (Join-Path $Sdk 'cmdline-tools\latest'); Inner = 'cmdline-tools'
       Url  = 'https://dl.google.com/android/repository/commandlinetools-win-17093898_latest.zip'
       Hash = '967ec3b35648fec8bb5720e2745b04073767a1ce' }
    @{ Name = 'Gradle 9.9.4'; Algorithm = 'SHA256'; Target = $GradleDist; Inner = 'gradle-*'
       Url  = 'https://services.gradle.org/distributions/gradle-9.9.4-bin.zip'
       Hash = 'b2e9488498a2495d12f499d55c9a16fc48b1961ef051d384e13276e333de9f9b' }
    @{ Name = 'scrcpy 5.2'; Algorithm = 'SHA256'; Target = $ScrcpyDir; Inner = 'scrcpy-*'
       Url  = 'https://github.com/Genymobile/scrcpy/releases/download/v5.2/scrcpy-win64-v5.2.zip'
       Hash = 'f5f70ed1f7fa09577f1b6d79743623bfd52f325c5e4d3c37eec6771d8234e0fa' }
)

function Assert-Success([string]$What) {
    if ($LASTEXITCODE -ne 0) { Write-Host "Помилка: $What (код $LASTEXITCODE)"; exit $LASTEXITCODE }
}

function Assert-File([string]$Path, [string]$Hint) {
    if (-not (Test-Path $Path)) { Write-Host "Немає файла $Path. $Hint"; exit 1 }
}

function Install-Archive($Item) {
    if (Test-Path $Item.Target) { Write-Host "$($Item.Name): уже є"; return }
    Write-Host "$($Item.Name): завантаження..."
    $zip = Join-Path $env:TEMP 'download.zip'
    $unpacked = Join-Path $env:TEMP 'unpacked'
    curl.exe --fail --location --silent --show-error --retry 3 --output $zip $Item.Url
    Assert-Success "завантаження $($Item.Name)"
    if ((Get-FileHash $zip -Algorithm $Item.Algorithm).Hash -ne $Item.Hash) { throw "$($Item.Name): контрольна сума не збігається" }
    if (Test-Path $unpacked) { Remove-Item $unpacked -Recurse -Force }
    # tar є у Windows 10 і розпаковує великі архіви значно швидше за Expand-Archive
    New-Item -ItemType Directory -Force -Path $unpacked, (Split-Path -Parent $Item.Target) | Out-Null
    & "$env:SystemRoot\System32\tar.exe" -xf $zip -C $unpacked
    Assert-Success "розпакування $($Item.Name)"
    Move-Item (Get-Item (Join-Path $unpacked $Item.Inner)).FullName $Item.Target
    Remove-Item $zip, $unpacked -Recurse -Force
    Write-Host "$($Item.Name): готово"
}

function Install-SdkPackages {
    # Нові інструменти Google самі про ліцензію не питають, тому показуємо її текст і чекаємо відповіді людини
    $catalog = Join-Path $env:TEMP 'repository.xml'
    curl.exe --fail --location --silent --show-error --output $catalog 'https://dl.google.com/android/repository/repository2-3.xml'
    Assert-Success 'завантаження тексту ліцензії'
    $xml = New-Object System.Xml.XmlDocument
    $xml.Load($catalog)
    Write-Host $xml.SelectSingleNode("//license[@id='android-sdk-license']").InnerText
    Write-Host 'Той самий текст: https://developer.android.com/studio/terms'
    Write-Host "Буде встановлено: $($SdkPackages -join ', ')"
    if ((Read-Host 'Приймаєте умови ліцензії Android SDK? (так/ні)').Trim() -notin 'так', 'yes') {
        Write-Host 'Ліцензію не прийнято, пакети SDK не встановлено.'
        exit 1
    }
    & $AndroidCli --no-metrics "--sdk=$Sdk" sdk install $SdkPackages
    Assert-Success 'встановлення пакетів SDK'
    Write-Host 'Готово: Android SDK встановлено.'
}

function Invoke-Gradle([string[]]$Tasks) {
    Assert-File $Gradle 'Спочатку: .\tools\mobile.ps1 setup'
    Assert-File $Adb 'Спочатку: .\tools\mobile.ps1 licenses'
    & $Gradle -p $Mobile --console=plain $Tasks
    Assert-Success ($Tasks -join ' ')
}

New-Item -ItemType Directory -Force -Path $env:TEMP, $env:ANDROID_USER_HOME, $env:GRADLE_USER_HOME | Out-Null

switch ($Command) {
    'setup' {
        foreach ($item in $Downloads) { Install-Archive $item }
        if (-not (Test-Path $Adb)) {
            Write-Host 'Залишилося прийняти ліцензію Android SDK. Виконайте: .\tools\mobile.ps1 licenses'
        }
    }
    'licenses' {
        Assert-File $AndroidCli 'Спочатку: .\tools\mobile.ps1 setup'
        Install-SdkPackages
    }
    'test' {
        Invoke-Gradle 'testDebugUnitTest'
        Write-Host 'Тести пройдено.'
    }
    'build' {
        Invoke-Gradle 'assembleDebug'
        Write-Host "APK: $Apk"
    }
    'install' {
        Assert-File $Adb 'Спочатку: .\tools\mobile.ps1 licenses'
        Assert-File $Apk 'Спочатку: .\tools\mobile.ps1 build'
        & $Adb devices
        # Телефон звертається до localhost, а запит іде кабелем на цей комп'ютер
        & $Adb reverse tcp:8080 tcp:8080
        Assert-Success "під'єднання телефона (увімкніть «Налагодження USB» і дозвольте його на екрані телефона)"
        & $Adb reverse tcp:8443 tcp:8443
        & $Adb install -r $Apk
        Assert-Success 'встановлення'
        Write-Host 'Готово. Адреса сервера в застосунку: http://localhost:8080'
    }
    'screen' {
        Assert-File (Join-Path $ScrcpyDir 'scrcpy.exe') 'Спочатку: .\tools\mobile.ps1 setup'
        $env:ADB = $Adb
        & (Join-Path $ScrcpyDir 'scrcpy.exe') --window-title 'AquaStar'
    }
    'clean' {
        Invoke-Gradle 'clean'
    }
}
