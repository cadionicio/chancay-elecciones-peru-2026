@echo off
chcp 65001 >nul
title Proceso FIMI
cd /d "%~dp0"

REM Activar el entorno virtual (si existe)
if exist "venv\Scripts\activate.bat" call "venv\Scripts\activate.bat"

:menu
cls
echo ==================================================
echo                  PROCESO FIMI
echo ==================================================
echo.
echo   [1]  Extraer datos  (Twitter, YouTube, TikTok, Noticias)
echo   [2]  Transformar y analizar
echo   [3]  Generar reportes Excel
echo.
echo   [0]  Salir
echo.
set /p op=Elige una opcion y pulsa Enter: 

if "%op%"=="1" ( call :do_extraer  & pause & goto menu )
if "%op%"=="2" ( call :do_analizar & pause & goto menu )
if "%op%"=="3" ( call :do_reportes & pause & goto menu )
if "%op%"=="0" exit
goto menu


REM ================= SUBRUTINAS =================

:do_extraer
echo.
echo --- EXTRACCION ---
python reset_flags.py
python scripts\ext\ext_twitter.py
python scripts\ext\ext_youtube.py
python scripts\ext\ext_tiktok.py
python scripts\ext\ext_noticias.py
echo --- Extraccion finalizada ---
exit /b

:do_analizar
echo.
echo --- TRANSFORMACION Y ANALISIS ---
python scripts\etl\etl_cleaner.py
python scripts\etl\transformador.py
python scripts\mod\mod_sentimiento.py
python scripts\mod\mod_coordinacion.py
python scripts\mod\mod_red.py
python scripts\mod\mod_narrativas_fimi.py
python scripts\mod\mod_fimi.py
echo --- Analisis finalizado ---
exit /b

:do_reportes
echo.
echo --- REPORTES ---
python reporte_twitter.py
python reporte_youtube.py
python reporte_tiktok.py
python reporte_noticias.py
python reporte_general.py
echo --- Reportes generados ---
exit /b
