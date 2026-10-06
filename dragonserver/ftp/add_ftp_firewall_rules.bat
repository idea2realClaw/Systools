@echo off
echo 正在添加 FTP 防火墙规则（需要管理员权限）...
netsh advfirewall firewall add rule name="FTP Server Port 21" dir=in action=allow protocol=TCP localport=21
netsh advfirewall firewall add rule name="FTP Passive Ports 60000-60100" dir=in action=allow protocol=TCP localport=60000-60100
REM 龙族广播网站（缺省 Web），新开的端口，其他设备访问需放行
netsh advfirewall firewall add rule name="Dragon Broadcast Web Port 80" dir=in action=allow protocol=TCP localport=80
echo.
echo 防火墙规则添加完成！（21 / 60000-60100 / 80）
pause
