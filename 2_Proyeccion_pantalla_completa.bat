@echo off
rem Abre la proyeccion a pantalla completa (Alt+F4 para salir). Requiere Unreal Engine 5.8.
set "UE=C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%UE%" (
  echo No se encontro Unreal Engine 5.8 en la ruta por defecto.
  echo Abre CardioMapping.uproject con doble clic y pulsa Play.
  pause
  exit /b
)
start "" "%UE%" "%~dp0CardioMapping.uproject" -game -fullscreen -ResX=1920 -ResY=1080
