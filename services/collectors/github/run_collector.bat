@echo off

echo ==========================================
echo OpenDevWatch Daily Automation Started
echo ==========================================

cd /d "G:\git files\OpenDevWatch"

echo.
echo [1/4] Collecting GitHub data...
python services\collectors\github\repositories.py

IF ERRORLEVEL 1 (
    echo.
    echo ERROR: Data collection failed.
    echo GitHub will NOT be updated.
    exit /b 1
)

echo.
echo [2/4] Adding updated data...
git add .

echo.
echo [3/4] Creating commit...

git diff --cached --quiet

IF ERRORLEVEL 1 (
    git commit -m "data: update OpenDevWatch snapshot"
) ELSE (
    echo No changes detected. Nothing to commit.
    exit /b 0
)

echo.
echo [4/4] Pushing to GitHub...

git push

IF ERRORLEVEL 1 (
    echo.
    echo ERROR: Git push failed.
    exit /b 1
)

echo.
echo ==========================================
echo OpenDevWatch Automation Completed
echo Data collected, committed, and pushed.
echo ==========================================

exit /b 0