#!/usr/bin/env powershell
<#
.SYNOPSIS
    Setup script for MNIST Classifier v2 - Install deps and generate test data

.DESCRIPTION
    1. Install Python dependencies from requirements.txt
    2. Copy test images from issue_project
    3. Generate mock model
    4. Verify setup

.EXAMPLE
    .\setup.sh
#>

Write-Host "=== MNIST Classifier v2 Setup ===" -ForegroundColor Green
Write-Host ""

# Step 1: Install dependencies
Write-Host "[1/3] Installing Python dependencies..." -ForegroundColor Cyan
pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Dependencies installed" -ForegroundColor Green
Write-Host ""

# Step 2: Copy test images from issue_project
Write-Host "[2/3] Copying test images from issue_project..." -ForegroundColor Cyan
$issueProjectPath = "..\issue_project\data"
if (Test-Path $issueProjectPath) {
    Copy-Item "$issueProjectPath\*.png" "data\" -Force
    Write-Host "✓ Test images copied" -ForegroundColor Green
} else {
    Write-Host "⚠ issue_project/data not found; test images may be missing" -ForegroundColor Yellow
}
Write-Host ""

# Step 3: Copy model from issue_project
Write-Host "[3/3] Copying model from issue_project..." -ForegroundColor Cyan
$issueProjectModel = "..\issue_project\models\mnist_model.npy"
if (Test-Path $issueProjectModel) {
    Copy-Item $issueProjectModel "models\" -Force
    Write-Host "✓ Model copied" -ForegroundColor Green
} else {
    Write-Host "⚠ Model not found in issue_project; generating test model..." -ForegroundColor Yellow
    python ..\issue_project\generate_test_data.py
}
Write-Host ""

# Verify setup
Write-Host "[Verify] Checking setup..." -ForegroundColor Cyan
$files_ok = (Test-Path "models/mnist_model.npy") -and `
            (Test-Path "data/test_digit_7.png") -and `
            (Test-Path "data/test_digit_3.png")

if ($files_ok) {
    Write-Host "✓ Setup complete! Run tests with: pytest tests/test_integration_v2.py -v" -ForegroundColor Green
} else {
    Write-Host "⚠ Some files are missing. Run setup again or manually copy files." -ForegroundColor Yellow
}
Write-Host ""
