$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
$toolsPath=Join-Path $projectRoot 'tools'
New-Item -ItemType Directory -Path $toolsPath -Force | Out-Null
$ffmpegExecutable=(Get-Command ffmpeg -ErrorAction Stop).Source
$ffprobeExecutable=(Get-Command ffprobe -ErrorAction Stop).Source
Copy-Item -LiteralPath $ffmpegExecutable -Destination (Join-Path $toolsPath 'ffmpeg.exe')
Copy-Item -LiteralPath $ffprobeExecutable -Destination (Join-Path $toolsPath 'ffprobe.exe')
$distributionRoot=Split-Path -Parent (Split-Path -Parent $ffmpegExecutable)
foreach($name in @('LICENSE','README.txt')){
    $sourcePath=Join-Path $distributionRoot $name
    if(Test-Path -LiteralPath $sourcePath){Copy-Item -LiteralPath $sourcePath -Destination (Join-Path $toolsPath ('FFmpeg-'+ $(if($name -eq 'LICENSE'){'LICENSE.txt'}else{'README.txt'})))}
}
if(-not (Test-Path -LiteralPath (Join-Path $distributionRoot 'LICENSE'))){throw 'Добавьте лицензию своей сборки FFmpeg в tools перед упаковкой.'}
