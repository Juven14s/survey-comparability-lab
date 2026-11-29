param(
    [ValidateSet('1.5b', '3b')]
    [string]$Model = '3b',
    [ValidateRange(1, 4)]
    [int]$Workers = 2,
    [switch]$Cold
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCommand) {
    $dockerPath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs\DockerDesktop\resources\bin\docker.exe'
    if (-not (Test-Path -LiteralPath $dockerPath)) { throw 'Docker CLI not found.' }
} else {
    $dockerPath = $dockerCommand.Source
}

$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Project environment missing. Create .venv and install .[dev] first.'
}

$modelConfig = if ($Model -eq '3b') {
    @{
        Hf = 'Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M'
        Alias = 'Qwen2.5-3B-Instruct-Q4_K_M'
        Slug = 'qwen3b'
    }
} else {
    @{
        Hf = 'Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M'
        Alias = 'Qwen2.5-1.5B-Instruct-Q4_K_M'
        Slug = 'qwen1.5b'
    }
}

$env:QWEN_HF_MODEL = $modelConfig.Hf
$env:LLM_MODEL = $modelConfig.Alias
$env:LLM_CACHE_PATH = ".cache\benchmark-v2-$($modelConfig.Slug).sqlite3"

if ($Cold) {
    $cacheRoot = [IO.Path]::GetFullPath((Join-Path $projectRoot '.cache'))
    $cacheTarget = [IO.Path]::GetFullPath((Join-Path $projectRoot $env:LLM_CACHE_PATH))
    if (-not $cacheTarget.StartsWith($cacheRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Unsafe cache target: $cacheTarget"
    }
    foreach ($suffix in @('', '-wal', '-shm')) {
        $candidate = $cacheTarget + $suffix
        if (Test-Path -LiteralPath $candidate) { Remove-Item -LiteralPath $candidate -Force }
    }
}

& $dockerPath compose up -d --force-recreate llm
$ready = $false
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8080/health' -TimeoutSec 2
        if ($health.status -eq 'ok') { $ready = $true; break }
    } catch {}
    Start-Sleep -Seconds 3
}
if (-not $ready) { throw 'llama.cpp did not become healthy.' }

$outputPath = "reports\hybrid-v2-$($modelConfig.Slug)-test.json"
& $pythonPath -m survey_guard.cli evaluate --method hybrid --split test --workers $Workers --output $outputPath
if ($LASTEXITCODE -ne 0) { throw "Benchmark failed with exit code $LASTEXITCODE" }
Write-Output "Benchmark written to $outputPath"

