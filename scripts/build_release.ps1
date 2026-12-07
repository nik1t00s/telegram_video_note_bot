$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try{
    & (Join-Path $PSScriptRoot 'prepare_tools.ps1')
    & .\.build-env\Scripts\python.exe scripts/build_icon.py
    if($LASTEXITCODE -ne 0){throw 'Icon build failed.'}
    & npm run dist
    if($LASTEXITCODE -ne 0){throw 'Application build failed.'}
    Copy-Item -LiteralPath assets\icon.ico -Destination dist\win-unpacked\VideoNoteStudio.ico
    $shortcutShell=New-Object -ComObject WScript.Shell
    $shortcut=$shortcutShell.CreateShortcut((Join-Path $projectRoot 'VideoNoteStudio.lnk'))
    $shortcut.TargetPath=Join-Path $projectRoot 'dist\win-unpacked\VideoNoteStudio.exe'
    $shortcut.WorkingDirectory=$projectRoot
    $shortcut.IconLocation=(Join-Path $projectRoot 'assets\icon.ico')+',0'
    $shortcut.Description='VideoNote Studio — мастерская Telegram-кружков'
    $shortcut.Save()
}finally{Pop-Location}
