$ErrorActionPreference = 'Stop'
if (-not (Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue)) {
    throw 'Install x64 CPython 3.12 and add python.exe to PATH.'
}
python.exe -I -B -X utf8 "$PSScriptRoot\tools\standalone.py" install @args
exit $LASTEXITCODE
