param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $icon = Join-Path $PSScriptRoot 'pdf_sheet_composer/assets/app.ico'
    $options = @(
        '--noconfirm', '--onefile', '--windowed',
        '--name', 'pdf拼接',
        '--icon', $icon,
        '--add-data', "$icon;pdf_sheet_composer/assets",
        '--collect-data', 'tkinterdnd2',
        '--distpath', 'dist',
        '--workpath', 'build/work',
        '--specpath', 'build',
        'main.py'
    )
    & $Python -m PyInstaller @options
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }
    Get-Item -LiteralPath 'dist/pdf拼接.exe'
} finally {
    Pop-Location
}
