# Focused package development gate, not native acceptance.
param(
    [switch]$ProviderPilot,
    [switch]$AllProfiles,
    [switch]$Embedding,
    [switch]$Pydantic
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Python {
    & python @args
    if ($LASTEXITCODE -ne 0) { throw "Python stage failed (exit $LASTEXITCODE)" }
}
Invoke-Python -m unittest discover -s tests -p "test_ciae_*.py" -v
Invoke-Python -m satou.tools.ciae_qa_report_h40 development
Invoke-Python -m satou.tools.ciae_qa_report_h40 evaluation
Invoke-Python -m satou.tools.ciae_adaptive_eval_h40
if ($ProviderPilot -or $AllProfiles) {
    Write-Host 'Groq model-list access probe (no inference or user data)'
    $probe = & python -m satou.providers.ciae_model_benchmark_h40 --provider groq --probe-access --allow-synthetic-model-call --load-project-env
    if ($LASTEXITCODE -ne 0) { throw 'Groq access probe failed' }
    $probe | Write-Host
    $access = ($probe -join "`n") | ConvertFrom-Json
    $common = @('--dataset','evaluation','--limit','12','--sampling','balanced','--retrieval-method','lexical','--allow-synthetic-model-call')
    if ($access.status -eq 'ok' -and $access.model_listed -eq $true) {
        Invoke-Python -m satou.providers.ciae_model_benchmark_h40 --provider groq --load-project-env @common
    } else {
        Write-Host 'Groq inference skipped: model-list access not verified'
    }
    $profiles = @('baseline','no-think-256')
    if ($AllProfiles) { $profiles = @('baseline','no-think-128','no-think-256','no-think-512','default-512') }
    foreach ($profile in $profiles) {
        Write-Host "Ollama profile: $profile"
        Invoke-Python -m satou.providers.ciae_model_benchmark_h40 --provider ollama --profile $profile @common
    }
}
if ($Embedding) {
    Invoke-Python -m satou.providers.ciae_embedding_benchmark_h40 --allow-local-embedding
}
if ($Pydantic) {
    Invoke-Python -m satou.providers.ciae_pydantic_smoke_h40
}
Write-Host 'Development gate finished. Inspect model metrics; this is not provider or native acceptance.'
