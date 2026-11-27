@echo off
rem Abre la proyeccion en una ventana de 1920x1080. Requiere Unreal Engine 5.8.
set "UE=C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
if not exist "%UE%" (
  echo No se encontro Unreal Engine 5.8 en la ruta por defecto.
  echo Abre CardioMapping.uproject con doble clic y pulsa Play.
  pause
  exit /b
)
start "" "%UE%" "%~dp0CardioMapping.uproject" -game -windowed -ResX=1920 -ResY=1080 -WinX=0 -WinY=0
