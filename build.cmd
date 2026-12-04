@echo off
setlocal
cd /d "%~dp0"
if not defined VERSION set VERSION=1.4.0
set GDPI_VER=0.2.3rc3
set GDPI_ZIP=goodbyedpi-0.2.3rc3-2
set SYS=%WINDIR%\System32
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe

:: The bypass engine (bin\nu-engine.exe) is built from source by engine\build.sh on GitHub
:: Actions and passed in with NU_ENGINE_DIR. Without it (quick local builds) the official
:: GoodbyeDPI release binaries are used instead, renamed.

:: 1. Fetch GoodbyeDPI (official release) if not already present
if defined NU_ENGINE_DIR goto :compile
if not exist vendor\%GDPI_ZIP%\x86_64\goodbyedpi.exe (
  echo Downloading GoodbyeDPI %GDPI_VER% ...
  if not exist vendor mkdir vendor
  "%SYS%\curl.exe" -sL -o vendor\gdpi.zip https://github.com/ValdikSS/GoodbyeDPI/releases/download/%GDPI_VER%/%GDPI_ZIP%.zip || goto :err
  "%SYS%\tar.exe" -xf vendor\gdpi.zip -C vendor || goto :err
  del vendor\gdpi.zip
)

:compile
:: 2. Compile
if exist dist rmdir /s /q dist
mkdir dist\NetUnblock\bin
"%CSC%" /nologo /codepage:65001 /target:winexe /optimize+ /platform:x64 /out:dist\NetUnblock\NetUnblock.exe ^
  /win32manifest:src\app.manifest /win32icon:src\icon.ico ^
  /resource:src\donate.txt,donate.txt /resource:src\upi_qr.png,upi_qr.png ^
  /r:System.ServiceProcess.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Core.dll ^
  src\NetUnblock.cs || goto :err

:: 3. Bundle the engine + licenses
mkdir dist\NetUnblock\licenses
if defined NU_ENGINE_DIR (
  copy /y "%NU_ENGINE_DIR%\bin\*" dist\NetUnblock\bin\ >nul || goto :err
  copy /y "%NU_ENGINE_DIR%\licenses\*" dist\NetUnblock\licenses\ >nul || goto :err
) else (
  copy /y vendor\%GDPI_ZIP%\x86_64\goodbyedpi.exe dist\NetUnblock\bin\nu-engine.exe >nul || goto :err
  copy /y vendor\%GDPI_ZIP%\x86_64\WinDivert.dll dist\NetUnblock\bin\ >nul || goto :err
  copy /y vendor\%GDPI_ZIP%\x86_64\WinDivert64.sys dist\NetUnblock\bin\ >nul || goto :err
  copy /y vendor\%GDPI_ZIP%\licenses\* dist\NetUnblock\licenses\ >nul
)
copy /y LICENSE dist\NetUnblock\licenses\LICENSE-NetUnblock.txt >nul

:: 4. Zip (skipped on CI, where the zip is made after signing)
if defined NU_NO_ZIP goto :done
"%SYS%\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "Compress-Archive -Force -Path dist\NetUnblock -DestinationPath dist\NetUnblock.zip" || goto :err
:done
echo.
echo Built: dist\NetUnblock
exit /b 0

:err
echo BUILD FAILED
exit /b 1
