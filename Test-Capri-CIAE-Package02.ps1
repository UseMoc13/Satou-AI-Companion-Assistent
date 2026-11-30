# Consolidated offline CIAE + H36 regression; no model calls or desktop mutations.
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
        Invoke-PythonCheck @("-c",'import json; from satou.tools.ciae_retrieval_benchmark_h40 import compare; r=compare(); r["rules"].pop("results",None); [v.pop("results",None) for v in r["retrieval"]]; print(json.dumps(r,ensure_ascii=False,indent=2))')
    }
    Invoke-QACheck "CIAE frozen 200-case evaluation" {
        Invoke-PythonCheck @("-c",'import json; from satou.tools.ciae_eval_runner_h40 import evaluate; r=evaluate(); r.pop("results",None); print(json.dumps(r,ensure_ascii=False,indent=2))')
    }
    Invoke-QACheck "H36 desktop and .NET regression" {
        & (Join-Path $PSScriptRoot "Test-Capri-Desktop-Suite.ps1")
    }
    if ($failures.Count -gt 0) { throw ("CIAE automated QA FAILED: " + ($failures -join "; ")) }
    Write-Host "CIAE offline + H36 regression PASS. Model and native browser acceptance remain pending." -ForegroundColor Green
} finally { Pop-Location }
