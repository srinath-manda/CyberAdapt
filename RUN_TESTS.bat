@echo off
setlocal
cd /d "%~dp0"
echo ======================================================================
echo CyberAdapt - Comprehensive Verification and Test Suite
echo ======================================================================
echo.
echo [1/2] Running Fast Cryptographic and Live-Stream Validation...
python tests\verify_fast.py
if errorlevel 1 goto error

echo.
echo [2/2] Running Dashboard and Cyber-Physical Regression Tests...
python -m unittest discover -s tests -p "test_dashboard.py" -v
if errorlevel 1 goto error
python -m unittest discover -s tests -p "test_sim.py" -v
if errorlevel 1 goto error

echo.
echo ======================================================================
echo ALL VERIFICATION CHECKS PASSED SUCCESSFULLY!
echo ======================================================================
goto end

:error
echo.
echo [ERROR] One or more tests failed!
pause
exit /b 1

:end
pause
