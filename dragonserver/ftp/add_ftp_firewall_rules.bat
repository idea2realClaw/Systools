@echo off
echo Adding FTP firewall rules (admin rights required)...
netsh advfirewall firewall add rule name="FTP Server Port 21" dir=in action=allow protocol=TCP localport=21
netsh advfirewall firewall add rule name="FTP Passive Ports 60000-60100" dir=in action=allow protocol=TCP localport=60000-60100
REM Longzu broadcast web (default Web) new port; other devices need this allowed.
netsh advfirewall firewall add rule name="Dragon Broadcast Web Port 80" dir=in action=allow protocol=TCP localport=80
echo.
echo Firewall rules added! (21 / 60000-60100 / 80)
pause
