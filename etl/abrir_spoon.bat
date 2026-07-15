@echo off
REM ============================================================
REM  Lab 11 - Abre Pentaho Spoon con el entorno correcto
REM  Uso: doble clic en este archivo (con Docker ya levantado)
REM ============================================================

REM --- Ruta donde se descomprimio Pentaho (editar si es otra) ---
set PDI_HOME=C:\pentaho\data-integration

REM --- Java: si tienes un JDK 11 portable, apunta aqui. Si no,
REM     se usa el Java del sistema. ---
if exist "C:\pentaho\jdk11" set PENTAHO_JAVA_HOME=C:\pentaho\jdk11

if not exist "%PDI_HOME%\Spoon.bat" (
  echo [ERROR] No se encontro %PDI_HOME%\Spoon.bat
  echo Descomprime pdi-ce-9.4.0.0-343.zip en C:\pentaho
  pause
  exit /b 1
)

echo Abriendo Spoon...
cd /d "%PDI_HOME%"
call Spoon.bat
