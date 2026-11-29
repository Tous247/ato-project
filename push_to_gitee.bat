@echo off
chcp 65001 >nul
setlocal
set "GIT=D:\browserDownload\git\Git\cmd\git.exe"
if not exist "%GIT%" set "GIT=git"

cd /d %~dp0

if "%~1"=="" goto usage
if "%~2"=="" goto usage

set "GUSER=%~1"
set "GREPO=%~2"
set "URL=https://gitee.com/%GUSER%/%GREPO%.git"

echo === 当前状态 ===
"%GIT%" log --oneline --decorate -5
echo.

echo === 分支改为 main ===
"%GIT%" branch -M main

echo === 配置 gitee 远程 ===
"%GIT%" remote remove gitee >nul 2>nul
"%GIT%" remote add gitee "%URL%"
"%GIT%" remote -v

echo.
echo === 推送（首次会要求输入 Gitee 账号与密码/私人令牌）===
"%GIT%" push -u gitee main
if errorlevel 1 goto fail

"%GIT%" push gitee --tags
if errorlevel 1 goto fail

echo.
echo === 完成 ===
echo 仓库地址：https://gitee.com/%GUSER%/%GREPO%
echo 请把上面的链接填进 README.md 第十节、docs/项目书.md 第九节和 Word 报告第 8 章。
pause
exit /b 0

:usage
echo 用法：push_to_gitee.bat ^<Gitee用户名^> ^<仓库名^>
echo 例：  push_to_gitee.bat Tous247 ato-project
echo.
echo 前提：已在 gitee.com 新建一个【空仓库】（不要勾选初始化 README）。
pause
exit /b 1

:fail
echo.
echo [失败] 推送未完成，常见原因：
echo   1) Gitee 仓库未创建或名字不一致；
echo   2) 账号密码错误（Gitee 建议使用「私人令牌」作为密码）；
echo   3) 网络问题，可重试。
pause
exit /b 1
