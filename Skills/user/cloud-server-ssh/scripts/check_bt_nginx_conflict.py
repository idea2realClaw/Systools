#!/usr/bin/env python3
"""检查宝塔面板环境中的 Nginx / 站点部署冲突。"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ssh_client import SSHClient


CHECKS = [
    ("宝塔面板信息", "bt default 2>/dev/null || true"),
    ("80/443/8888 端口占用", "ss -tlnp | grep -E ':(80|443|8888)\\b' || true"),
    ("Nginx 进程", "ps -ef | grep [n]ginx || true"),
    ("systemd nginx 状态", "systemctl status nginx --no-pager -l | sed -n '1,25p' || true"),
    ("系统 nginx 二进制与版本", "command -v nginx || true; readlink -f $(command -v nginx) 2>/dev/null || true; nginx -V 2>&1 | head -n 2 || true"),
    ("宝塔目录", "ls -ld /www/server/nginx /www/server/panel /www/wwwroot 2>/dev/null || true"),
    ("宝塔 Nginx 站点配置", "find /www/server/panel/vhost/nginx -maxdepth 1 -type f 2>/dev/null | sed -n '1,20p' || true"),
    ("系统 Nginx 站点配置", "ls -l /etc/nginx/sites-available/idea2real /etc/nginx/sites-enabled/idea2real 2>/dev/null || true; ls -ld /var/www/idea2real 2>/dev/null || true"),
    ("系统包 nginx", "dpkg -l | grep nginx || rpm -qa | grep nginx || true"),
]


def run_check(client, title, command):
    success, msg, stdout, stderr, code = client.exec_command(command)
    return {
        "title": title,
        "command": command,
        "success": success,
        "message": msg,
        "exit_code": code,
        "stdout": stdout.strip(),
        "stderr": stderr.strip(),
    }


def build_summary(results):
    combined = "\n".join(
        "\n".join(filter(None, [item.get("stdout", ""), item.get("stderr", "")]))
        for item in results
    )

    ports_text = next((item["stdout"] for item in results if item["title"] == "80/443/8888 端口占用"), "")
    proc_text = next((item["stdout"] for item in results if item["title"] == "Nginx 进程"), "")
    pkg_text = next((item["stdout"] for item in results if item["title"] == "系统包 nginx"), "")
    sys_site_text = next((item["stdout"] for item in results if item["title"] == "系统 Nginx 站点配置"), "")

    has_bt_panel = "/www/server/panel" in combined or "Bt-Panel" in combined or ":8888" in ports_text
    has_bt_nginx = "/www/server/nginx" in combined or "/www/server/panel/vhost/nginx" in combined
    has_system_nginx = "/usr/sbin/nginx" in combined or bool(re.search(r"\bnginx\b", pkg_text))
    has_system_site = "/etc/nginx/sites-available/idea2real" in sys_site_text or "/var/www/idea2real" in sys_site_text
    master_count = len(re.findall(r"nginx: master process", proc_text))

    findings = []
    suggestions = []
    risk = "low"

    if has_bt_panel:
        findings.append("检测到宝塔面板环境。")
    else:
        findings.append("未明显检测到宝塔面板特征，可能不是标准宝塔环境。")

    if has_bt_nginx:
        findings.append("检测到宝塔自己的 Nginx 目录或站点配置路径。")

    if has_system_nginx:
        findings.append("检测到系统包形式安装的 Nginx。")

    if has_bt_panel and has_system_nginx and has_bt_nginx:
        risk = "high"
        findings.append("同时存在宝塔 Nginx 与系统 Nginx，属于高概率双套 Nginx 并存。")
        suggestions.append("不要继续把站点写到 /etc/nginx/sites-available/ 或 /var/www/ 下当作主路径。")
        suggestions.append("优先通过宝塔面板创建站点，或把站点文件部署到 /www/wwwroot/<站点目录>/。")
        suggestions.append("如需修改 Nginx 配置，应优先检查宝塔生成的配置文件，而不是只改系统 nginx。")

    if has_system_site and has_bt_panel:
        risk = "high"
        findings.append("检测到 idea2real 已写入系统 Nginx 路径，这和宝塔托管路径不一致。")
        suggestions.append("当前 deploy.sh 的思路更像纯系统 nginx 部署，不适合直接套在宝塔服务器上。")

    if master_count > 1:
        risk = "high"
        findings.append(f"发现 {master_count} 个 Nginx master 进程，需重点排查是否重复启动。")

    if ":80" in ports_text and ":443" in ports_text:
        findings.append("80/443 端口已有服务监听。")
    if ":8888" in ports_text:
        findings.append("8888 端口已监听，符合宝塔面板常见端口特征。")

    if not suggestions:
        suggestions.append("先确认实际站点根目录和生效中的 Nginx 配置文件，再决定是否继续部署。")
        suggestions.append("若服务器以宝塔为主，后续部署建议统一走宝塔站点目录与宝塔生成的配置。")

    return {
        "risk": risk,
        "findings": findings,
        "suggestions": suggestions,
    }


def print_text_report(summary, results):
    risk_map = {
        "low": "低",
        "medium": "中",
        "high": "高",
    }
    print("=== 宝塔 / Nginx 冲突排查 ===")
    print(f"风险等级: {risk_map.get(summary['risk'], summary['risk'])}")
    print()
    print("结论:")
    for item in summary["findings"]:
        print(f"- {item}")
    print()
    print("建议:")
    for item in summary["suggestions"]:
        print(f"- {item}")
    print()

    for result in results:
        print(f"=== {result['title']} ===")
        print(f"命令: {result['command']}")
        if result["stdout"]:
            print("--- 标准输出 ---")
            print(result["stdout"])
        if result["stderr"]:
            print("--- 标准错误 ---")
            print(result["stderr"])
        if not result["stdout"] and not result["stderr"]:
            print("(无输出)")
        print()


def main():
    parser = argparse.ArgumentParser(description="排查宝塔面板与 Nginx 的常见冲突")
    parser.add_argument("--json", "-j", action="store_true", help="以 JSON 输出结果")
    args = parser.parse_args()

    client = SSHClient()
    results = []
    try:
        for title, command in CHECKS:
            results.append(run_check(client, title, command))
    finally:
        client.close()

    summary = build_summary(results)
    payload = {
        "summary": summary,
        "checks": results,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print_text_report(summary, results)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
