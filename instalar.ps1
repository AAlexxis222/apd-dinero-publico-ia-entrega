<#
Instalador del proyecto APD "El dinero publico para la IA" (Windows).

Uso, desde la carpeta del repo:
    powershell -ExecutionPolicy Bypass -File .\instalar.ps1               # importa el almacen ya cargado (rapido)
    powershell -ExecutionPolicy Bypass -File .\instalar.ps1 -ConPentaho   # reconstruye el almacen con el job de Pentaho (~30 min)

Se puede relanzar las veces que haga falta: cada paso se salta si ya esta hecho.
#>
param(
    [switch]$ConPentaho,
    [string]$PentahoDir = "C:\Pentaho\data-integration"
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "AAlexxis222/apd-dinero-publico-ia-entrega"
$Tag = "datos-2026-11-26"
$PdiUrl = "https://github.com/ambientelivre/legacy-pentaho-ce/releases/download/pdi-ce-9.4.0.0-343/pdi-ce-9.4.0.0-343.zip"
$JarUrl = "https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/8.4.0/mysql-connector-j-8.4.0.jar"
$Root = $PSScriptRoot
# Windows' own bsdtar reads zip files; the GNU tar that Git puts on PATH does not.
$Tar = "$env:SystemRoot\System32\tar.exe"
Set-Location $Root

function Paso($t) { Write-Host "`n== $t" -ForegroundColor Cyan }
function Falla($t) { Write-Host "`nERROR: $t" -ForegroundColor Red; exit 1 }
function Comprobar($t) { if ($LASTEXITCODE -ne 0) { Falla $t } }
function Refrescar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function Instalar-Winget($id) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { Falla "Falta winget (App Installer de la Microsoft Store). Instala $id a mano y relanza." }
    Write-Host "Instalando $id con winget..."
    winget install -e --id $id --accept-source-agreements --accept-package-agreements --silent
    Refrescar-Path
}
function Leer-Env {
    $e = @{}
    Get-Content "$Root\.env" | Where-Object { $_ -match "^[A-Z_]+=" } | ForEach-Object { $k, $v = $_ -split "=", 2; $e[$k] = $v }
    return $e
}

# ---------------------------------------------------------------------------
Paso "1/6 Python y dependencias"
# Windows PowerShell 5.1 turns redirected native stderr into exceptions under "Stop",
# so every function that redirects stderr lowers it locally.
function Probar-Python($exe, $pre) {
    $ErrorActionPreference = "Continue"
    try { return ((& $exe @pre -c "import sys; print(sys.version_info >= (3, 9))" 2>$null) -eq "True") } catch { return $false }
}
$Py = "$Root\.venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    if (Probar-Python "py" @("-3")) { $base = "py"; $pre = @("-3") }
    elseif (Probar-Python "python" @()) { $base = "python"; $pre = @() }
    else {
        Instalar-Winget "Python.Python.3.12"
        if (-not (Probar-Python "py" @("-3"))) { Falla "Python instalado pero no aparece. Cierra esta ventana, abre otra y relanza." }
        $base = "py"; $pre = @("-3")
    }
    & $base @pre -m venv .venv; Comprobar "no se pudo crear el entorno .venv"
}
& $Py -m pip install --disable-pip-version-check -q -r requirements.txt; Comprobar "fallo pip install"
Write-Host "OK: $(& $Py --version) en .venv"

# ---------------------------------------------------------------------------
Paso "2/6 MySQL"
$Mysql = (Get-Command mysql.exe -ErrorAction SilentlyContinue).Source
if (-not $Mysql) {
    $Mysql = Get-ChildItem "C:\Program Files\MySQL\MySQL Server *\bin\mysql.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $Mysql) {
    Falla "No encuentro MySQL Server. Instala MySQL 8.4 con el MySQL Installer (https://dev.mysql.com/downloads/installer/), usuario root, puerto 3306, y relanza."
}
$svc = Get-Service "MySQL*" -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch "Router" } | Select-Object -First 1
if ($svc -and $svc.Status -ne "Running") {
    Write-Host "El servicio $($svc.Name) esta parado. Se pide permiso de administrador para arrancarlo..."
    Start-Process powershell -Verb RunAs -Wait -ArgumentList "-NoProfile", "-Command", "Start-Service $($svc.Name)"
}
if (-not (Test-Path "$Root\.env")) {
    $u = Read-Host "Usuario de MySQL [root]"; if (-not $u) { $u = "root" }
    $s = Read-Host "Contrasena de MySQL para $u" -AsSecureString
    $p = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
    [IO.File]::WriteAllLines("$Root\.env", [string[]]@(
        "# MySQL local. NO se sube a GitHub (.gitignore).",
        "MYSQL_HOST=127.0.0.1", "MYSQL_PORT=3306", "MYSQL_USER=$u", "MYSQL_PASSWORD=$p"))
}
& { $ErrorActionPreference = "Continue"; & $Py -c "import sys; sys.path.insert(0, 'scripts'); import instalar_bd; instalar_bd.count('mysql.db')" 2>$null }
if ($LASTEXITCODE -ne 0) { Remove-Item "$Root\.env"; Falla "No conecto a MySQL con ese usuario y contrasena (o el servicio no arranca). Relanza para volver a escribirlos." }
Write-Host "OK: conexion a MySQL ($Mysql)"

# ---------------------------------------------------------------------------
Paso "3/6 Java y Pentaho Data Integration 9.4"
function Java-Valido($exe) {
    $ErrorActionPreference = "Continue"
    try { $v = (& $exe -version 2>&1 | Out-String) } catch { return $false }
    if ($v -match 'version "(1\.)?(\d+)') { $m = [int]$Matches[2]; return ($m -ge 11 -and $m -le 18) }
    return $false
}
$javaOk = $false
if ($env:PENTAHO_JAVA_HOME) { $javaOk = Java-Valido "$env:PENTAHO_JAVA_HOME\bin\java.exe" }
if (-not $javaOk) { $javaOk = Java-Valido "java" }
if (-not $javaOk) {
    $jdk = Get-ChildItem "C:\Program Files\Eclipse Adoptium\jdk-17*" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $jdk) {
        Instalar-Winget "EclipseAdoptium.Temurin.17.JDK"
        $jdk = Get-ChildItem "C:\Program Files\Eclipse Adoptium\jdk-17*" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if (-not $jdk) { Falla "Pentaho 9.4 necesita Java 11 a 18 y no lo encuentro tras instalarlo." }
    [Environment]::SetEnvironmentVariable("PENTAHO_JAVA_HOME", $jdk.FullName, "User")
    $env:PENTAHO_JAVA_HOME = $jdk.FullName
}
if (-not (Test-Path "$PentahoDir\Spoon.bat")) {
    $parent = Split-Path $PentahoDir
    if ((Split-Path $PentahoDir -Leaf) -ne "data-integration") { Falla "-PentahoDir tiene que acabar en \data-integration" }
    Write-Host "Descargando Pentaho PDI CE 9.4 (385 MB) en $parent..."
    New-Item -ItemType Directory -Force $parent | Out-Null
    $zip = "$env:TEMP\pdi-ce-9.4.0.0-343.zip"
    curl.exe -fL --retry 3 -o $zip $PdiUrl; Comprobar "fallo la descarga de Pentaho"
    & $Tar -xf $zip -C $parent; Comprobar "fallo al descomprimir Pentaho"
    Remove-Item $zip
    # The zip ships the .bat files with Unix line endings and cmd.exe will not run them.
    Get-ChildItem "$PentahoDir\*.bat" | ForEach-Object {
        $t = [IO.File]::ReadAllText($_.FullName)
        [IO.File]::WriteAllText($_.FullName, ($t -replace "`r?`n", "`r`n"))
    }
}
if (-not (Get-ChildItem "$PentahoDir\lib\mysql-connector-j-*.jar" -ErrorAction SilentlyContinue)) {
    curl.exe -fL --retry 3 -o "$PentahoDir\lib\mysql-connector-j-8.4.0.jar" $JarUrl; Comprobar "fallo la descarga del driver de MySQL"
}
# Pentaho reads the connection variables from kettle.properties (the .ktr never hold passwords).
$e = Leer-Env
$kp = "$env:USERPROFILE\.kettle\kettle.properties"
New-Item -ItemType Directory -Force (Split-Path $kp) | Out-Null
$lines = @()
if (Test-Path $kp) { $lines = @(Get-Content $kp | Where-Object { $_ -notmatch "^APD_" }) }
$lines += "APD_DB_HOST=$($e.MYSQL_HOST)", "APD_DB_PORT=$($e.MYSQL_PORT)", "APD_DB_USER=$($e.MYSQL_USER)",
    "APD_DB_PASSWORD=$($e.MYSQL_PASSWORD -replace '\\', '\\')", "APD_PYTHON=$($Py -replace '\\', '/')"
[IO.File]::WriteAllLines($kp, [string[]]$lines)
Write-Host "OK: Pentaho en $PentahoDir, variables APD_* en $kp"

# ---------------------------------------------------------------------------
Paso "4/6 Datos (release $Tag del repo)"
function Token-GitHub {
    $ErrorActionPreference = "Continue"
    $cred = "protocol=https`nhost=github.com`n`n" | git credential fill 2>$null
    $line = $cred | Where-Object { $_ -like "password=*" } | Select-Object -First 1
    if ($line) { return $line.Substring(9) }
    if (Get-Command gh -ErrorAction SilentlyContinue) { return (gh auth token 2>$null) }
    return $null
}
$tok = Token-GitHub
$hdr = @{ "User-Agent" = "apd-instalador" }
if ($tok) { $hdr["Authorization"] = "Bearer $tok" }
try { $assets = (Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/tags/$Tag" -Headers $hdr -ErrorAction Stop).assets }
catch { Falla "No puedo leer el release $Tag de $Repo. Tienes acceso al repo? (git clone tiene que haber funcionado)" }
function Bajar($name) {
    $dest = "$Root\datos\$name"
    if (Test-Path $dest) { return }
    $a = $assets | Where-Object { $_.name -eq $name }
    if (-not $a) { Falla "El release no tiene $name" }
    Write-Host "Descargando $name ($([math]::Round($a.size / 1MB)) MB)..."
    $auth = @(); if ($tok) { $auth = @("-H", "Authorization: Bearer $tok") }
    curl.exe -fL --retry 3 @auth -H "Accept: application/octet-stream" -H "User-Agent: apd-instalador" -o "$dest.part" $a.url
    Comprobar "fallo la descarga de $name"
    Move-Item -Force "$dest.part" $dest
}
New-Item -ItemType Directory -Force "$Root\datos" | Out-Null
Bajar "cordis-h2020projects-csv.zip"
Bajar "cordis-HORIZONprojects-csv.zip"
& $Py scripts\descargar.py cordis; Comprobar "fallo al descomprimir CORDIS"
# The zip is deleted only after a full extraction, so a leftover zip means "extract again".
if (-not (Test-Path "$Root\datos\bdns\conteos.json") -or (Test-Path "$Root\datos\bdns_concesiones.zip")) {
    Bajar "bdns_concesiones.zip"
    Write-Host "Descomprimiendo la BDNS (4.266 paginas)..."
    & $Tar -xf "$Root\datos\bdns_concesiones.zip" -C "$Root\datos"; Comprobar "fallo al descomprimir la BDNS"
    Remove-Item "$Root\datos\bdns_concesiones.zip"
}
if (-not $ConPentaho) { Bajar "apd_dw.sql.gz" }
Write-Host "OK: datos en $Root\datos"

# ---------------------------------------------------------------------------
Paso "5/6 Staging y almacen en MySQL"
Write-Host "Cargando apd_staging (unos 15 min la primera vez)..."
& $Py scripts\instalar_bd.py staging; Comprobar "fallo la carga del staging"
if ($ConPentaho) {
    Write-Host "Ejecutando JOB_INI_CARGA_COMPLETA con Kitchen (unos 30 min)..."
    & "$PentahoDir\Kitchen.bat" "-file:$Root\etl\JOB_INI_CARGA_COMPLETA.kjb" "-param:CARGAR_STAGING=N" "-param:LOTE_CARGA=CARGA_INICIAL" "-level:Basic"
    Comprobar "fallo el job de Pentaho (mira el log de arriba)"
} else {
    & $Py scripts\instalar_bd.py almacen; Comprobar "fallo la importacion de apd_dw"
}

# ---------------------------------------------------------------------------
Paso "6/6 Comprobacion"
& $Py scripts\instalar_bd.py comprobar; Comprobar "los conteos no cuadran con la carga de referencia"
Write-Host "`nTodo instalado. Siguiente: lee MANUAL.md y abre $PentahoDir\Spoon.bat" -ForegroundColor Green
