$ErrorActionPreference = 'Stop'
python.exe -I -B -X utf8 "$PSScriptRoot\tools\desktop.py" @args
exit $LASTEXITCODE
