param(
    [ValidateSet('up', 'down', 'build', 'logs', 'test')]
    [string]$Action = 'up'
)

$ErrorActionPreference = 'Stop'
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
    $fallback = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs\DockerDesktop\resources\bin\docker.exe'
    if (-not (Test-Path -LiteralPath $fallback)) {
        throw 'Docker CLI not found.'
    }
    $docker = $fallback
} else {
    $docker = $docker.Source
}

switch ($Action) {
    'up'    { & $docker compose up --build }
    'down'  { & $docker compose down }
    'build' { & $docker compose build }
    'logs'  { & $docker compose logs --follow }
    'test'  { & $docker build --target runtime -t survey-comparability-lab:test .; & $docker run --rm survey-comparability-lab:test python -m survey_guard.cli validate }
}

