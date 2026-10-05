@echo off
echo 正在添加 FTP 防火墙规则（需要管理员权限）...
netsh advfirewall firewall add rule name="FTP Server Port 21" dir=in action=allow protocol=TCP localport=21
netsh advfirewall firewall add rule name="FTP Passive Ports 60000-60100" dir=in action=allow protocol=TCP localport=60000-60100
echo.
echo 防火墙规则添加完成！
pause
