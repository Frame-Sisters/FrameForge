# First half of the installation: a Python of the program's own and its environment, then setup.py.
# Nothing is installed into Windows; everything goes into the FrameForge folder. Safe to run again.
#   powershell -ExecutionPolicy Bypass -File installer\setup.ps1 [-Train] [-Score] [-Nodes <custom_nodes>]
param([switch]$Train, [switch]$Score, [string]$Nodes = "", [switch]$Pause, [string]$Lang = "")

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # the progress bar makes downloads in Windows PowerShell very slow
$root = Split-Path -Parent $PSScriptRoot
$pythonVersion = "3.12.10"
$pythonSha = "0EB85C2DFCCCCF1B17352DE4C397F69194035B7D37149EACC16F1147D93DE3B8"   # nuget.org/packages/python
$log = Join-Path $root "setup.log"   # setup.py adds its own output to the same file

function Note($text) { try { Add-Content -LiteralPath $log -Value $text -Encoding UTF8 } catch {} }

# the texts in the language of the installer (setup-words.json); English if there is none
if (-not $Lang) {
    $ui = (Get-UICulture).Name
    if ($ui -match "^zh-(TW|HK|MO|Hant)") { $Lang = "zhHant" } elseif ($ui -like "zh*") { $Lang = "zhHans" } else { $Lang = $ui.Split("-")[0] }
}
$words = $null
try {
    $all = [IO.File]::ReadAllText((Join-Path $PSScriptRoot "setup-words.json"), [Text.Encoding]::UTF8) | ConvertFrom-Json
    if (-not $all.$Lang) { $Lang = "en" }
    $words = $all.$Lang
} catch { Note "setup-words.json: $($_.Exception.Message)" }
function Say($key) { if ($words) { $words.$key -f $args } else { "$key $args" } }

function Finish($code) {
    Note ("=== setup ended with code $code")
    if ($code -ne 0) { Write-Host ("`n" + (Say unfinished $code) + "`n" + (Say log $log)) -ForegroundColor Yellow }
    if ($Pause -and $code -ne 0) { Read-Host (Say press_enter) | Out-Null }
    exit $code
}

Note ("`n=== setup started " + [DateTime]::Now.ToString("yyyy-MM-dd HH:mm:ss") + ", Windows " + [Environment]::OSVersion.Version)
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $python = Join-Path $root "python\python.exe"
    if (-not (Test-Path -LiteralPath $python)) {
        Write-Host (Say python $pythonVersion)
        $package = Join-Path $root "python.zip"
        Invoke-WebRequest -UseBasicParsing "https://www.nuget.org/api/v2/package/python/$pythonVersion" -OutFile $package
        # .NET directly: Get-FileHash and Expand-Archive come from PowerShell modules that do not load on every Windows
        $sha = [Security.Cryptography.SHA256]::Create()
        $stream = [IO.File]::OpenRead($package)
        try { $hash = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace("-", "") } finally { $stream.Dispose() }
        if ($hash -ne $pythonSha) {
            Remove-Item -LiteralPath $package
            throw (Say bad_python)
        }
        $unpacked = Join-Path $root "python_unpacked"
        # What an interrupted run left: ZipFile does not write over files, and Move-Item would put "tools" inside an old folder.
        # Only a folder that is this script's own is removed. One of the person's with the same name stops the setup.
        foreach ($pair in @(@($unpacked, "_rels", "python.nuspec"), @((Join-Path $root "python"), "python3.dll", "Lib\os.py"))) {
            $old = $pair[0]
            if (Test-Path -LiteralPath $old) {
                $own = (Test-Path -LiteralPath (Join-Path $old $pair[1])) -or (Test-Path -LiteralPath (Join-Path $old $pair[2]))
                $empty = -not (Get-ChildItem -LiteralPath $old -Force | Select-Object -First 1)
                if (-not ($own -or $empty)) { throw (Say not_ours $old) }
                Remove-Item -LiteralPath $old -Recurse -Force
            }
        }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($package, $unpacked)
        Move-Item -LiteralPath (Join-Path $unpacked "tools") -Destination (Join-Path $root "python")
        Remove-Item -LiteralPath $unpacked -Recurse -Force
        Remove-Item -LiteralPath $package
    }
    $venv = Join-Path $root ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $venv)) {
        $ErrorActionPreference = "Continue"   # or the first line on stderr would end the script before it is in the log
        & $python -m venv (Join-Path $root ".venv") 2>&1 | ForEach-Object { Write-Host "$_"; Note "$_" }
        $code = $LASTEXITCODE
        $ErrorActionPreference = "Stop"
        if ($code -ne 0) { throw (Say no_venv $code) }
    }
    $arguments = @("-X", "utf8", "-u", (Join-Path $PSScriptRoot "setup.py"), "--lang", $Lang)
    if ($Train) { $arguments += "--train" }
    if ($Score) { $arguments += "--score" }
    if ($Nodes) { $arguments += @("--nodes", $Nodes) }
    & $venv @arguments
    Finish $LASTEXITCODE
}
catch {
    Write-Host "`n$($_.Exception.Message)" -ForegroundColor Red
    Note "$($_.Exception.Message)`n$($_.InvocationInfo.PositionMessage)"
    Finish 1
}
