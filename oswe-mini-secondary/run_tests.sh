@echo off
python -m pytest -q --maxfail=1 --disable-warnings > results\pytest_output.txt
if %ERRORLEVEL% NEQ 0 (
    echo "Some tests failed. See results\pytest_output.txt" 
) else (
    echo "All tests passed. Output saved to results\pytest_output.txt"
)
