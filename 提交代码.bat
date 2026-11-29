@echo off
setlocal
cd /d %~dp0
set "GIT=D:\browserDownload\git\Git\cmd\git.exe"
if not exist "%GIT%" set "GIT=git"

echo ============================================================
echo   StudyCard AI  -  push code to remote repository
echo ============================================================
echo.
echo [1] Local commits:
"%GIT%" log --oneline -5
echo.
echo [2] Working tree:
"%GIT%" status --short
echo.

set /p PLAT=Platform  [1 = Gitee (default) , 2 = GitHub] : 
set /p GUSER=Username on that platform : 
set /p GREPO=Repository name (e.g. ato-project) : 
if "%PLAT%"=="2" (
  set "URL=https://github.com/%GUSER%/%GREPO%.git"
  set "RNAME=origin"
) else (
  set "URL=https://gitee.com/%GUSER%/%GREPO%.git"
  set "RNAME=gitee"
)

echo.
echo Remote : %RNAME%  ->  %URL%
"%GIT%" remote remove %RNAME% >nul 2>nul
"%GIT%" remote add %RNAME% "%URL%"
"%GIT%" branch -M main
"%GIT%" add -A
"%GIT%" commit -m "docs: final updates before submission" >nul 2>nul

echo.
echo Pushing now. When prompted:
echo    Username = your account name
echo    Password = PERSONAL ACCESS TOKEN (not your login password)
echo.
"%GIT%" push -u %RNAME% main
if errorlevel 1 goto fail
"%GIT%" push %RNAME% --tags
if errorlevel 1 goto fail

echo.
echo ============================================================
echo   DONE.  Open this URL to verify:
echo   %URL%
echo ============================================================
pause
exit /b 0

:fail
echo.
echo ============================================================
echo   FAILED. Common reasons:
echo    1) The remote repository was not created yet
echo    2) Password was used instead of a personal access token
echo    3) The remote repo has an initial commit (run:
echo         git pull %RNAME% main --allow-unrelated-histories )
echo ============================================================
pause
exit /b 1
