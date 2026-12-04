param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$toolRoot = Join-Path $PSScriptRoot 'tools'
New-Item -ItemType Directory -Path $toolRoot -Force | Out-Null
$archive = Join-Path $toolRoot 'kanimal-SE-1.3.31-windows.zip'
$expected = '563147E3FC5B781059E4BCA3514F90ED4E028C56BADDCECE08603BB71CEE2CD1'
if (!(Test-Path -LiteralPath $archive)) {
    Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/skairunner/kanimal-SE/releases/download/1.3.31/Windows.Self.contained.zip' -OutFile $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'Converter archive hash mismatch. Inspect the download before trying again.'
}
$converterRoot = Join-Path $toolRoot 'kanimal-SE-1.3.31'
Expand-Archive -LiteralPath $archive -DestinationPath $converterRoot -Force
& $Python -m pip install --no-cache-dir --only-binary=:all: --upgrade --target (Join-Path $toolRoot 'python-packages') 'Pillow==11.3.0'
if ($LASTEXITCODE -ne 0) { throw 'Could not stage Pillow into the local tool directory.' }
Write-Output 'Animation tools are ready in original-art/tools. No global Python packages were changed.'
