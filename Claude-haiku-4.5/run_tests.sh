#!/usr/bin/env powershell
<#
.SYNOPSIS
    Run all integration tests for MNIST Classifier v2

.DESCRIPTION
    1. Run test suite
    2. Collect metrics
    3. Generate report
    4. Output results in results/

.EXAMPLE
    .\run_tests.sh
#>

Write-Host "=== MNIST Classifier v2 Integration Tests ===" -ForegroundColor Green
Write-Host ""

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$resultsDir = "results"
$logsDir = "logs"

# Create output directories
New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null
New-Item -ItemType Directory -Path $logsDir -Force | Out-Null

Write-Host "[1/3] Running pytest test suite..." -ForegroundColor Cyan
pytest tests/test_integration_v2.py -v --tb=short `
    --json-report `
    --json-report-file="$resultsDir/test_results_v2_$timestamp.json" `
    2>&1 | Tee-Object -FilePath "$logsDir/pytest_$timestamp.log"

$testExitCode = $LASTEXITCODE
Write-Host ""

if ($testExitCode -eq 0) {
    Write-Host "✓ All tests passed!" -ForegroundColor Green
} else {
    Write-Host "⚠ Some tests failed. See results/ for details." -ForegroundColor Yellow
}
Write-Host ""

# Summary
Write-Host "[2/3] Generating test summary..." -ForegroundColor Cyan
$summary = @{
    timestamp = $timestamp
    total_tests = (pytest --collect-only tests/test_integration_v2.py -q | Measure-Object -Line).Lines
    test_exit_code = $testExitCode
    logs_dir = $logsDir
    results_dir = $resultsDir
}

$summary | ConvertTo-Json | Out-File "$resultsDir/test_summary_$timestamp.json"
Write-Host "✓ Summary written to $resultsDir/test_summary_$timestamp.json" -ForegroundColor Green
Write-Host ""

# Report
Write-Host "[3/3] Test Report" -ForegroundColor Cyan
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
Write-Host "Results directory: $resultsDir/" -ForegroundColor White
Write-Host "Logs directory: $logsDir/" -ForegroundColor White
Write-Host ""

if ($testExitCode -eq 0) {
    Write-Host "Status: ✓ PASSED" -ForegroundColor Green
} else {
    Write-Host "Status: ✗ FAILED" -ForegroundColor Red
}

Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

exit $testExitCode
