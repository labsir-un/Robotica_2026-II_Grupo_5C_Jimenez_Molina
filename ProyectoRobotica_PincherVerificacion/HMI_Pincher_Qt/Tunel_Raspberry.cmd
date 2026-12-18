@echo off
setlocal
echo Mantenga esta ventana abierta durante la supervision. Ctrl+C cierra el tunel.
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -L 127.0.0.1:8765:127.0.0.1:8765 -L 127.0.0.1:8080:127.0.0.1:8080 pincher@192.168.1.6
if errorlevel 1 pause
