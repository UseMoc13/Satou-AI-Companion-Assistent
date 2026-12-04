# Consolidated CIAE + H36 regression; offline unless explicit IntentModelPilot. No desktop mutations.
param(
    [switch]$IntentModelPilot,
    [ValidateRange(1,28)][int]$IntentCases = 14,
    [ValidateSet("default-512","no-think-256")][string]$IntentProfile = "default-512",
    [ValidateRange(15,120)][int]$IntentTimeout = 45
)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
$failures = [System.Collections.Generic.List[string]]::new()
function Invoke-QACheck {
    param([string]$Name, [scriptblock]$Action)
    Write-Host ("`n[CIAE QA] " + $Name) -ForegroundColor Cyan
    try { & $Action }
    catch {
        $failures.Add($Name)
        Write-Warning ("QA failed: " + $Name + ". " + $_.Exception.Message)
    }
}
function Invoke-PythonCheck {
    param([string[]]$Arguments)
    & python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Python returned exit code $LASTEXITCODE" }
}
try {
    Invoke-QACheck "CIAE compile" { Invoke-PythonCheck @("-m","compileall","-q","satou") }
    Invoke-QACheck "CIAE offline unit tests" {
        Invoke-PythonCheck @("-m","unittest","discover","-s","tests","-p","test_ciae_*.py","-v")
    }
    Invoke-QACheck "CIAE development metrics" {
        Invoke-PythonCheck @("-m","satou.tools.ciae_qa_report_h40","development")
    }
    Invoke-QACheck "CIAE frozen 200-case evaluation" {
        Invoke-PythonCheck @("-m","satou.tools.ciae_qa_report_h40","evaluation")
    }
    Invoke-QACheck "CIAE adaptive contrast evaluation" {
        Invoke-PythonCheck @("-m","satou.tools.ciae_adaptive_eval_h40")
    }
    Invoke-QACheck "CIAE intent review offline baseline" {
        Invoke-PythonCheck @("-m","satou.providers.ciae_intent_review_pilot")
    }
    if ($IntentModelPilot) {
        Invoke-QACheck "CIAE local Qwen intent pilot" {
            Invoke-PythonCheck @("-m","satou.providers.ciae_intent_review_pilot","--allow-local-model","--profile","$IntentProfile","--limit","$IntentCases","--timeout","$IntentTimeout")
        }
    }
    Invoke-QACheck "H36 desktop and .NET regression" {
        & (Join-Path $PSScriptRoot "Test-Capri-Desktop-Suite.ps1")
    }
    if ($failures.Count -gt 0) { throw ("CIAE automated QA FAILED: " + ($failures -join "; ")) }
    Write-Host "CIAE offline + H36 regression PASS. Model and native browser acceptance remain pending." -ForegroundColor Green
} finally { Pop-Location }
