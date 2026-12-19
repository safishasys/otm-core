$ErrorActionPreference = 'Stop'
$target = $env:MAPMYTREE_SSH_TARGET
if (!$target) { throw 'Set MAPMYTREE_SSH_TARGET to the deployment SSH destination.' }
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-CheckedCommand {
    param([string] $Program, [string[]] $Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE) { throw "$Program failed ($LASTEXITCODE)" }
}
$revision = git rev-parse --short=12 HEAD
if ($revision -notmatch '^[0-9a-f]{12}$') {throw 'Cannot resolve revision'}
$build = Join-Path $PWD "tmp/vps-release-$revision-$(Get-Date -Format yyyyMMddHHmmss)"
New-Item -ItemType Directory "$build/app" | Out-Null
Invoke-CheckedCommand git @('archive','--format=tar','-o',"$build/src.tar",'HEAD')
Invoke-CheckedCommand tar @('-xf',"$build/src.tar",'-C',"$build/app")
Copy-Item assets/js/shim/reverse.js "$build/app/assets/js/shim/reverse.js"
Invoke-CheckedCommand docker @('run','--rm','-v',"${build}/app:/app",'-v',"${PWD}/node_modules:/app/node_modules:ro",'-w','/app','node:4.8','npm','run','build')
if ((Get-Content "$build/app/static/webpack-stats.json" -Raw | ConvertFrom-Json).status -ne 'done') {throw 'Webpack failed'}
Invoke-CheckedCommand tar @('-czf',"$build/$revision.tgz",'-C',"$build/app",'.')
Invoke-CheckedCommand scp @("$build/$revision.tgz","${target}:mapmytree-stage/")
Invoke-CheckedCommand ssh @($target,"bash /opt/mapmytree/deployment/release.sh $revision")
