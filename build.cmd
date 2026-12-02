@echo off
setlocal
cd /d "%~dp0"
set VERSION=1.1.0
set GDPI_VER=0.2.3rc3
set GDPI_ZIP=goodbyedpi-0.2.3rc3-2
set SYS=%WINDIR%\System32
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe

:: 1. Fetch GoodbyeDPI (official release) if not already present
if not exist vendor\%GDPI_ZIP%\x86_64\goodbyedpi.exe (
  echo Downloading GoodbyeDPI %GDPI_VER% ...
  if not exist vendor mkdir vendor
  "%SYS%\curl.exe" -sL -o vendor\gdpi.zip https://github.com/ValdikSS/GoodbyeDPI/releases/download/%GDPI_VER%/%GDPI_ZIP%.zip || goto :err
  "%SYS%\tar.exe" -xf vendor\gdpi.zip -C vendor || goto :err
  del vendor\gdpi.zip
)

:: 2. Compile
if exist dist rmdir /s /q dist
mkdir dist\NetUnblock\bin
"%CSC%" /nologo /target:winexe /optimize+ /platform:x64 /out:dist\NetUnblock\NetUnblock.exe ^
  /win32manifest:src\app.manifest /win32icon:src\icon.ico ^
  /resource:src\donate.txt,donate.txt /resource:src\upi_qr.png,upi_qr.png ^
  /r:System.ServiceProcess.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Core.dll ^
  src\NetUnblock.cs || goto :err

:: 3. Bundle GoodbyeDPI + licenses
copy /y vendor\%GDPI_ZIP%\x86_64\* dist\NetUnblock\bin\ >nul
mkdir dist\NetUnblock\licenses
copy /y vendor\%GDPI_ZIP%\licenses\* dist\NetUnblock\licenses\ >nul
copy /y LICENSE dist\NetUnblock\licenses\LICENSE-NetUnblock.txt >nul
copy /y README.md dist\NetUnblock\ >nul

:: 4. Zip
"%SYS%\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "Compress-Archive -Force -Path dist\NetUnblock -DestinationPath dist\NetUnblock-v%VERSION%.zip" || goto :err
echo.
echo Built: dist\NetUnblock\NetUnblock.exe and dist\NetUnblock-v%VERSION%.zip
exit /b 0

:err
echo BUILD FAILED
exit /b 1
