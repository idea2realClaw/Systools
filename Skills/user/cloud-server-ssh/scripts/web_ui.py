#!/usr/bin/env python3
"""本地 WebUI：通过浏览器运维远端 SSH 服务器。"""

import argparse
import datetime
import json
import os
import posixpath
import shlex
import sys
from pathlib import Path

try:
    from flask import Flask, render_template_string, request
except ImportError as exc:
    raise SystemExit("缺少 Flask，请先执行: python -m pip install -r C:\\Users\\zhuxi\\.workbuddy\\skills\\cloud-server-ssh\\requirements.txt") from exc

sys.path.insert(0, str(Path(__file__).parent))
from check_bt_nginx_conflict import CHECKS, build_summary, run_check
from ssh_client import SSHClient


app = Flask(__name__)

NGINX_ACTIONS = {
    "status": "systemctl status nginx --no-pager",
    "test": "nginx -t",
    "reload": "systemctl reload nginx",
    "restart": "systemctl restart nginx",
}

SERVICE_ACTIONS = {
    "status": "systemctl status {service} --no-pager",
    "start": "systemctl start {service}",
    "stop": "systemctl stop {service}",
    "restart": "systemctl restart {service}",
    "logs": "journalctl -u {service} --no-pager -n 50",
}

TERMINAL_STATE = {
    "cwd": "~",
    "history": [],
}

# WebUI 自身运行时信息
WEBUI_META = {
    "start_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    "pid": os.getpid(),
    "listen_host": "127.0.0.1",
    "listen_port": 8765,
}

PAGE_TEMPLATE = r"""
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>cloud-server-ssh WebUI</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0f172a;
      --panel: #111827;
      --card: #1f2937;
      --line: #334155;
      --text: #e5e7eb;
      --muted: #94a3b8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --bad: #ef4444;
      --accent: #60a5fa;
      --terminal: #86efac;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", "PingFang SC", system-ui, sans-serif;
      background: linear-gradient(180deg, #020617 0%, var(--bg) 100%);
      color: var(--text);
    }
    /* ── 布局 ──────────────────────────────────────────────── */
    .wrap {
      max-width: 1400px;
      margin: 0 auto;
      padding: 24px;
    }
    /* 顶部 WebUI 主卡片 */
    .hero {
      padding: 24px;
      margin-bottom: 0;
    }
    /* 主体：左栏约 2/3 + 右侧结果栏约 1/3 */
    .layout {
      display: grid;
      grid-template-columns: minmax(0, 2fr) minmax(320px, 1fr);
      gap: 18px;
      align-items: start;
    }
    .main-column {
      min-width: 0;
    }
    /* 右侧结果侧边栏，固定跟随滚动 */
    .sidebar {
      position: sticky;
      top: 24px;
    }
    .terminal-panel {
      border-radius: 16px;
      border: 1px solid var(--line);
      background: rgba(1, 4, 9, 0.96);
      box-shadow: 0 8px 24px rgba(0,0,0,0.4);
      overflow: hidden;
    }
    .terminal-panel-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 14px;
      background: rgba(17, 24, 39, 0.95);
      border-bottom: 1px solid var(--line);
      font-size: 13px;
      font-weight: 600;
    }
    .terminal-panel-header .cwd-badge {
      font-size: 11px;
      background: rgba(30,41,59,0.8);
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 2px 8px;
      color: var(--terminal);
      font-family: "Cascadia Code", Consolas, monospace;
    }
    .result-sidebar .card {
      padding: 18px;
    }
    .result-sidebar .result {
      margin-top: 0;
      padding: 0;
      background: transparent;
      border: none;
      box-shadow: none;
    }
    .result-sidebar pre {
      max-height: 260px;
    }

    /* ── 卡片 ───────────────────────────────────────────────── */
    .hero, .card, .result {
      background: rgba(17, 24, 39, 0.92);
      border: 1px solid var(--line);
      border-radius: 16px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25);
    }
    h1, h2, h3 { margin: 0 0 12px; }
    .muted { color: var(--muted); }
    .meta {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
      margin-top: 16px;
    }
    .meta div, .hint {
      background: rgba(30, 41, 59, 0.72);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 12px 14px;
    }
    .toolbar {
      display: grid;
      grid-template-columns: minmax(0, 1fr);
      gap: 12px;
      margin-top: 18px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
      margin-top: 18px;
    }
    .card {
      padding: 18px;
    }
    .wide {
      grid-column: 1 / -1;
    }
    label {
      display: block;
      margin-bottom: 6px;
      font-size: 13px;
      color: var(--muted);
    }
    input, textarea, select, button {
      width: 100%;
      border-radius: 10px;
      border: 1px solid #475569;
      background: #0b1220;
      color: var(--text);
      padding: 10px 12px;
      font: inherit;
    }
    textarea { min-height: 100px; resize: vertical; }
    .actions {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-top: 10px;
    }
    .terminal-actions {
      display: grid;
      grid-template-columns: 2fr 1fr;
      gap: 10px;
      margin-top: 10px;
    }
    /* ── 按钮 ───────────────────────────────────────────────── */
    button {
      cursor: pointer;
      background: linear-gradient(135deg, #2563eb, #1d4ed8);
      border: none;
      font-weight: 600;
      transition: opacity .15s;
    }
    button:hover:not(:disabled) { opacity: .85; }
    button:disabled { opacity: .5; cursor: not-allowed; }
    /* 次要操作：灰色 = 谨慎操作，如"信任指纹"等不可逆操作 */
    button.secondary {
      background: linear-gradient(135deg, #374151, #1f2937);
    }
    /* 危险操作（可选扩展） */
    button.danger {
      background: linear-gradient(135deg, #dc2626, #991b1b);
    }
    /* ── 结果区 ─────────────────────────────────────────────── */
    .result {
      margin-top: 18px;
      padding: 18px;
    }
    .status-ok { color: var(--ok); }
    .status-bad { color: var(--bad); }
    pre {
      background: #020617;
      border: 1px solid #1e293b;
      border-radius: 12px;
      padding: 14px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13px;
      line-height: 1.55;
    }
    /* ── 终端屏幕 ────────────────────────────────────────────── */
    .terminal-screen {
      min-height: 320px;
      max-height: calc(100vh - 200px);
      background: transparent;
      color: var(--terminal);
      font-family: "Cascadia Code", Consolas, monospace;
      line-height: 1.6;
      padding: 14px;
      margin: 0;
      border: none;
      border-radius: 0;
      overflow-y: auto;
      font-size: 12.5px;
    }
    .small { font-size: 12px; }
    .two-col {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    /* ── 按钮颜色说明徽章 ───────────────────────────────────── */
    .btn-legend {
      display: flex;
      gap: 16px;
      flex-wrap: wrap;
      margin-top: 10px;
      font-size: 12px;
    }
    .btn-legend span {
      display: flex;
      align-items: center;
      gap: 6px;
      color: var(--muted);
    }
    .btn-legend .dot {
      width: 10px; height: 10px; border-radius: 3px; flex-shrink: 0;
    }
    .dot-blue  { background: #2563eb; }
    .dot-gray  { background: #374151; }
    @media (max-width: 1024px) {
      .layout { grid-template-columns: 1fr; }
      .sidebar { position: static; }
      .terminal-screen { max-height: 320px; }
    }
    @media (max-width: 860px) {
      .toolbar, .two-col, .terminal-actions { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <!-- ── 主体两栏布局：左主内容 + 右侧结果侧边栏 ───────── -->
    <div class="layout">

      <!-- 左栏：顶部 WebUI 卡片 + 功能卡片 -->
      <div class="main-column">
        <section class="hero">
          <h1>cloud-server-ssh WebUI</h1>
          <p class="muted">本地浏览器运维面板。密码只在当前请求里使用，不写入配置文件，不保存到磁盘。</p>
          <div class="meta">
            <div><strong>主机</strong><br>{{ server.host }}:{{ server.port }}</div>
            <div><strong>用户</strong><br>{{ server.username }}</div>
          </div>
          <div class="toolbar">
            <div>
              <label for="shared-password">SSH 密码（提交时注入本次表单，不落盘）</label>
              <input id="shared-password" type="password" autocomplete="off" placeholder="输入 root 密码或运维用户密码">
            </div>
          </div>
          <!-- 按钮颜色说明 -->
          <div class="btn-legend">
            <span><i class="dot dot-blue"></i><strong>蓝色按钮</strong>：常规操作（查询/测试/上传等），执行后可重复操作</span>
            <span><i class="dot dot-gray"></i><strong>灰色按钮</strong>：谨慎操作（信任指纹/写入配置/清空历史等），注意确认后再点</span>
          </div>
        </section>

        <section class="grid">
          <form class="card action-form" method="post" action="/action">
            <h2>快速检查</h2>
            <input type="hidden" name="password" class="password-target">
            <div class="actions">
              <button name="operation" value="hostkey.inspect" type="submit">检查主机指纹</button>
              <button name="operation" value="hostkey.trust" type="submit" class="secondary">信任当前主机指纹</button>
              <button name="operation" value="ssh.test" type="submit">测试 SSH 连接</button>
              <button name="operation" value="server.info" type="submit">查看服务器信息</button>
              <button name="operation" value="nginx.status" type="submit">Nginx 状态</button>
              <button name="operation" value="check.conflict" type="submit" class="secondary">宝塔/Nginx 冲突排查</button>
            </div>
          </form>

          <form class="card action-form" method="post" action="/action">
            <h2>Nginx 快捷操作</h2>
            <input type="hidden" name="password" class="password-target">
            <label for="nginx-action">操作</label>
            <select id="nginx-action" name="nginx_action">
              {% for item in nginx_actions %}
              <option value="{{ item }}">{{ item }}</option>
              {% endfor %}
            </select>
            <div class="actions">
              <button name="operation" value="nginx.run" type="submit">执行 Nginx 操作</button>
            </div>
          </form>

          <form class="card action-form" method="post" action="/action">
            <h2>服务管理</h2>
            <input type="hidden" name="password" class="password-target">
            <label for="service-name">服务名</label>
            <input id="service-name" name="service_name" placeholder="例如 nginx / docker / bt" value="{{ form_data.get('service_name', 'nginx') }}">
            <label for="service-action">动作</label>
            <select id="service-action" name="service_action">
              {% for item in service_actions %}
              <option value="{{ item }}" {% if form_data.get('service_action', 'status') == item %}selected{% endif %}>{{ item }}</option>
              {% endfor %}
            </select>
            <div class="actions">
              <button name="operation" value="service.run" type="submit">执行服务操作</button>
            </div>
          </form>

          <form class="card action-form" method="post" action="/action">
            <h2>目录上传</h2>
            <input type="hidden" name="password" class="password-target">
            <label for="upload-local-dir">本地目录路径</label>
            <input id="upload-local-dir" name="local_dir" placeholder="例如 D:\\site\\dist" value="{{ form_data.get('local_dir', '') }}">
            <label for="upload-remote-dir">远端目录路径</label>
            <input id="upload-remote-dir" name="remote_dir" placeholder="例如 /www/wwwroot/demo" value="{{ form_data.get('remote_dir', '/www/wwwroot/demo') }}">
            <div class="actions">
              <button name="operation" value="upload.dir" type="submit">上传整个目录</button>
            </div>
            <p class="small muted">读取本机目录路径，把整目录通过 SFTP 推到远端服务器。</p>
          </form>

          <form class="card action-form wide" method="post" action="/action">
            <h2>Bash 命令行终端</h2>
            <input type="hidden" name="password" class="password-target">
            <div class="two-col">
              <div>
                <label for="terminal-cwd">当前目录</label>
                <input id="terminal-cwd" name="terminal_cwd" value="{{ terminal_cwd }}" placeholder="~ 或 /www/wwwroot">
              </div>
              <div class="hint">
                <strong>终端说明</strong><br>
                支持直接输入 Bash 命令，也支持 <code>cd</code> 切目录；当前目录会在本地 WebUI 进程内保留。<br>
                <span class="muted" style="font-size:12px;">命令历史显示在下方，标准输出和结构化结果固定显示在右侧 →</span>
              </div>
            </div>
            <label for="terminal-command" style="margin-top:10px;">命令</label>
            <textarea id="terminal-command" name="command" placeholder="例如 pwd&#10;ls -lah&#10;cd /www/wwwroot && ls">{{ form_data.get('command', '') }}</textarea>
            <div class="terminal-actions">
              <button name="operation" value="terminal.run" type="submit">执行终端命令</button>
              <button name="operation" value="terminal.clear" type="submit" class="secondary">清空终端历史</button>
            </div>
          </form>

          <section class="card wide" style="padding:0;overflow:hidden;">
            <div class="terminal-panel-header">
              <span>🖥 终端输出</span>
              <span class="cwd-badge" id="terminal-inline-cwd">{{ terminal_cwd }}</span>
            </div>
            <pre class="terminal-screen" id="terminal-screen-main">{{ terminal_history_text }}</pre>
          </section>
        </section>


        <!-- WebUI 服务信息（底部）-->
        <section class="card wide" style="margin-top:18px;padding:18px;">
          <h2 style="display:flex;align-items:center;gap:8px;">
            <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--ok);box-shadow:0 0 8px var(--ok);"></span>
            WebUI 服务信息
          </h2>
          <div class="meta" style="margin-top:12px;">
            <div>
              <span class="muted">WebUI 地址</span><br>
              <strong><a href="http://{{ webui.listen_host }}:{{ webui.listen_port }}" target="_blank"
                style="color:var(--accent);text-decoration:none;">
                http://{{ webui.listen_host }}:{{ webui.listen_port }}
              </a></strong>
            </div>
            <div>
              <span class="muted">进程 PID</span><br>
              <strong>{{ webui.pid }}</strong>
            </div>
            <div>
              <span class="muted">启动时间</span><br>
              <strong>{{ webui.start_time }}</strong>
            </div>
            <div>
              <span class="muted">目标服务器</span><br>
              <strong>{{ server.host }}:{{ server.port }}</strong>
              <span class="muted">（用户 {{ server.username }}）</span>
            </div>
            <div>
              <span class="muted">终端当前目录</span><br>
              <code style="color:var(--terminal);">{{ terminal_cwd }}</code>
            </div>
          </div>
          <div style="margin-top:18px;">
            <h3 style="margin-bottom:10px;">常用前台命令</h3>
            <pre style="background:#010409;color:#93c5fd;font-size:12.5px;line-height:1.8;">
# 启动 WebUI（默认端口 8765）
python "{{ webui.skill_path }}" --host 127.0.0.1 --port 8765

# 指定端口启动
python "{{ webui.skill_path }}" --host 127.0.0.1 --port 9000

# 查看 WebUI 是否在运行（Windows PowerShell）
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*web_ui.py*' }

# 健康检查（直接确认服务存活）
curl http://127.0.0.1:8765/health

# 停止 WebUI
Stop-Process -Id {{ webui.pid }} -Force

# API 路由一览
# GET  /           主页面
# GET/POST /action 执行操作（快速检查 / 目录上传 / 终端命令 / Nginx / 服务管理）
# GET  /health     服务健康检查 + 服务器配置 JSON
</pre>
          </div>
          <div style="margin-top:18px;">
            <h3 style="margin-bottom:10px;">/action 支持的操作（operation 字段值）</h3>
            <div style="overflow-x:auto;">
              <table style="width:100%;border-collapse:collapse;font-size:13px;">
                <thead>
                  <tr style="border-bottom:1px solid var(--line);">
                    <th style="text-align:left;padding:8px 12px;color:var(--muted);">operation</th>
                    <th style="text-align:left;padding:8px 12px;color:var(--muted);">说明</th>
                    <th style="text-align:left;padding:8px 12px;color:var(--muted);">必填参数</th>
                  </tr>
                </thead>
                <tbody>
                  {% for row in action_table %}
                  <tr style="border-bottom:1px solid rgba(51,65,85,0.5);">
                    <td style="padding:8px 12px;"><code style="color:var(--accent);">{{ row.op }}</code></td>
                    <td style="padding:8px 12px;">{{ row.desc }}</td>
                    <td style="padding:8px 12px;color:var(--muted);font-size:12px;">{{ row.params }}</td>
                  </tr>
                  {% endfor %}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      </div><!-- /左栏 -->

      <!-- 右侧：标准输出和结构化结果（sticky）-->
      <div class="sidebar result-sidebar">
        <section class="card">
          <h2>标准输出和结构化结果</h2>
          <section class="result" id="result-box">
            {% if result %}
            <h2>{{ result.title }}</h2>
            <p class="{{ 'status-ok' if result.ok else 'status-bad' }}"><strong>{{ '成功' if result.ok else '失败' }}</strong> · {{ result.summary }}</p>
            {% if result.command %}
            <p class="small muted">命令：<code>{{ result.command }}</code></p>
            {% endif %}
            {% if result.stdout %}
            <h3>标准输出</h3>
            <pre>{{ result.stdout }}</pre>
            {% endif %}
            {% if result.stderr %}
            <h3>标准错误</h3>
            <pre>{{ result.stderr }}</pre>
            {% endif %}
            {% if result.data %}
            <h3>结构化结果</h3>
            <pre>{{ result.data }}</pre>
            {% endif %}
            {% else %}
            <h3>等待执行</h3>
            <p class="muted">点击任一按钮后，标准输出、标准错误和结构化结果会固定显示在这里。</p>
            {% endif %}
          </section>
        </section>
      </div><!-- /右侧侧边栏 -->


    </div><!-- /layout -->
  </div><!-- /wrap -->
  <script>
    // ── 结果渲染 ──────────────────────────────────────────────
    function showResult(data) {
      var box = document.getElementById('result-box');
      if (!box) return;
      var ok = data.ok;
      var html = '<h2>' + escHtml(data.title) + '</h2>'
        + '<p class="' + (ok ? 'status-ok' : 'status-bad') + '"><strong>'
        + (ok ? '成功' : '失败') + '</strong> · ' + escHtml(data.summary) + '</p>';
      if (data.command) html += '<p class="small muted">命令：<code>' + escHtml(data.command) + '</code></p>';
      if (data.stdout) html += '<h3>标准输出</h3><pre>' + escHtml(data.stdout) + '</pre>';
      if (data.stderr) html += '<h3>标准错误</h3><pre>' + escHtml(data.stderr) + '</pre>';
      if (data.data)   html += '<h3>结构化结果</h3><pre>' + escHtml(data.data) + '</pre>';
      box.innerHTML = html;
    }


    function escHtml(s) {
      return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }

    function showLoading(btn) {
      btn._origText = btn.textContent;
      btn.textContent = '⏳ 执行中…';
      btn.disabled = true;
    }
    function hideLoading(btn) {
      btn.textContent = btn._origText;
      btn.disabled = false;
    }

    // ── 核心：用 fetch 发 GET 请求到 /action ─────────────────
    function doAction(params, btn) {
      var pw = document.getElementById('shared-password').value;
      params.password = pw;
      var qs = Object.keys(params).map(function(k){
        return encodeURIComponent(k) + '=' + encodeURIComponent(params[k]);
      }).join('&');
      if (btn) showLoading(btn);
      fetch('/action?' + qs, {method:'GET'})
        .then(function(r){ return r.text(); })
        .then(function(html){
          var parser = new DOMParser();
          var doc = parser.parseFromString(html, 'text/html');

          // ── 更新右侧结果区 ───────────────────────────────
          var newResult = doc.getElementById('result-box');
          var box = document.getElementById('result-box');
          if (newResult && box) {
            box.innerHTML = newResult.innerHTML;
          } else if (box) {
            box.innerHTML = '<p class="status-ok">操作完成（无输出）</p>';
          }

          // ── 更新主区域终端输出 ────────────────────────────
          var newTerm = doc.getElementById('terminal-screen-main');
          var curTerm = document.getElementById('terminal-screen-main');
          if (newTerm && curTerm) {
            curTerm.textContent = newTerm.textContent;
            curTerm.scrollTop = curTerm.scrollHeight;
          }

          // ── 同步 terminal-cwd 输入框 ───────────────────────
          var newCwd = doc.getElementById('terminal-cwd');
          var curCwd = document.getElementById('terminal-cwd');
          if (newCwd && curCwd) curCwd.value = newCwd.value;

          // ── 同步终端 cwd 徽章 ──────────────────────────────
          var newCwdVal = newCwd ? newCwd.value : null;
          var badge = document.getElementById('terminal-inline-cwd');
          if (badge && newCwdVal) badge.textContent = newCwdVal;

        })
        .catch(function(err){
          var box = document.getElementById('result-box');
          if (box) {
            box.innerHTML = '<p class="status-bad"><strong>请求失败</strong> · ' + escHtml(String(err)) + '</p>';
          }
        })

        .finally(function(){ if (btn) hideLoading(btn); });
    }

    // ── 绑定所有按钮 ─────────────────────────────────────────
    document.addEventListener('DOMContentLoaded', function() {
      document.querySelectorAll('.action-form').forEach(function(form) {
        form.addEventListener('submit', function(e) {
          e.preventDefault();
        });
        form.querySelectorAll('button[name="operation"]').forEach(function(btn) {
          btn.addEventListener('click', function(e) {
            e.preventDefault();
            var params = { operation: btn.value };
            // 收集表单其他字段
            form.querySelectorAll('input[name], select[name], textarea[name]').forEach(function(el) {
              if (el.name && el.name !== 'password') params[el.name] = el.value;
            });
            doAction(params, btn);
          });
        });
      });
    });
  </script>
</body>
</html>
"""


def server_config():
    return SSHClient(host_key_policy="reject").safe_config()


def result_payload(title, ok, summary, stdout="", stderr="", data=None, command=""):
    return {
        "title": title,
        "ok": ok,
        "summary": summary,
        "stdout": stdout.strip() if isinstance(stdout, str) else stdout,
        "stderr": stderr.strip() if isinstance(stderr, str) else stderr,
        "data": json.dumps(data, ensure_ascii=False, indent=2) if data is not None else "",
        "command": command,
    }


def clip_console_text(text, limit=4000):
    text = (text or "").strip()
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return f"{text[:limit]}\n...（已截断，原始长度 {len(text)} 字符）"


def log_action_to_console(operation, form_data, result):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_form = {
        key: value
        for key, value in (form_data or {}).items()
        if key != "password" and value not in (None, "")
    }

    print(f"\n[{timestamp}] WebUI 操作: {operation or '-'}", flush=True)
    if safe_form:
        print("参数:", json.dumps(safe_form, ensure_ascii=False), flush=True)
    print(
        f"结果: {'成功' if result.get('ok') else '失败'} | {result.get('title', '')} | {result.get('summary', '')}",
        flush=True,
    )
    if result.get("command"):
        print(f"命令: {result['command']}", flush=True)

    for label, key in (("标准输出", "stdout"), ("标准错误", "stderr"), ("结构化结果", "data")):
        content = clip_console_text(result.get(key, ""))
        if content:
            print(f"--- {label} ---", flush=True)
            print(content, flush=True)

    print("-" * 72, flush=True)


def terminal_history_text():

    server = server_config()
    history = TERMINAL_STATE.get("history", [])
    if not history:
        return "终端还没有输出。先来一发：pwd"

    lines = []
    for entry in history:
        lines.append(f"{server['username']}@{server['host']}:{entry['cwd']}$ {entry['command']}")
        if entry.get("stdout"):
            lines.append(entry["stdout"])
        if entry.get("stderr"):
            lines.append(entry["stderr"])
        lines.append(f"[exit {entry.get('exit_code', 0)}]")
        lines.append("")
    return "\n".join(lines).strip()


def append_terminal_history(cwd, command, stdout, stderr, exit_code):
    history = TERMINAL_STATE.setdefault("history", [])
    history.append(
        {
            "cwd": cwd,
            "command": command,
            "stdout": stdout.strip(),
            "stderr": stderr.strip(),
            "exit_code": exit_code,
        }
    )
    if len(history) > 30:
        del history[:-30]


def clear_terminal_state():
    TERMINAL_STATE["cwd"] = "~"
    TERMINAL_STATE["history"] = []


def render_page(result=None, form_data=None):
    client = SSHClient(host_key_policy="reject")
    skill_script = str(Path(__file__).resolve())

    action_table = [
        {"op": "hostkey.inspect",  "desc": "检查远端主机指纹",          "params": "password"},
        {"op": "hostkey.trust",    "desc": "信任并写入 known_hosts",    "params": "password"},
        {"op": "ssh.test",         "desc": "测试 SSH 连接",             "params": "password"},
        {"op": "server.info",      "desc": "获取远端服务器信息",         "params": "password"},
        {"op": "nginx.status",     "desc": "查看 Nginx 状态",           "params": "password"},
        {"op": "nginx.run",        "desc": "执行 Nginx 操作",           "params": "password, nginx_action(status/test/reload/restart)"},
        {"op": "check.conflict",   "desc": "宝塔 / Nginx 冲突排查",     "params": "password"},
        {"op": "service.run",      "desc": "管理 systemd 服务",         "params": "password, service_name, service_action"},
        {"op": "upload.dir",       "desc": "上传本地目录到远端",         "params": "password, local_dir, remote_dir"},
        {"op": "terminal.run",     "desc": "执行 Bash 命令（支持 cd）",  "params": "password, command, terminal_cwd"},
        {"op": "terminal.clear",   "desc": "清空终端历史 + 重置目录",    "params": "-"},
    ]

    webui_info = dict(WEBUI_META)
    webui_info["skill_path"] = skill_script

    return render_template_string(
        PAGE_TEMPLATE,
        server=client.safe_config(),
        known_hosts_path=str(client.known_hosts_file),
        nginx_actions=sorted(NGINX_ACTIONS.keys()),
        service_actions=sorted(SERVICE_ACTIONS.keys()),
        result=result,
        form_data=form_data or {},
        terminal_cwd=TERMINAL_STATE.get("cwd", "~"),
        terminal_history_text=terminal_history_text(),
        webui=webui_info,
        action_table=action_table,
    )


def guidance_for_host_key(message):
    if "not found in known_hosts" in message or "Server '" in message:
        return f'{message}。请先在 WebUI 里点击「检查主机指纹」，确认无误后再点「信任当前主机指纹」。'
    return message


def connect_client(password):
    if not password:
        return None, result_payload("缺少密码", False, "请先在页面顶部输入 SSH 密码。")

    client = SSHClient(host_key_policy="reject")
    success, message = client.connect(password=password)
    if not success:
        client.close()
        return None, result_payload("SSH 连接失败", False, guidance_for_host_key(message))
    return client, None


def run_single_command(title, command, password):
    client, error = connect_client(password)
    if error:
        return error

    try:
        success, message, stdout, stderr, exit_code = client.exec_command(command)
        ok = success and exit_code == 0
        summary = "执行成功" if ok else guidance_for_host_key(stderr.strip() or message or f"退出码 {exit_code}")
        return result_payload(
            title,
            ok,
            summary,
            stdout=stdout,
            stderr=stderr,
            data={"exit_code": exit_code},
            command=command,
        )
    finally:
        client.close()


def collect_server_info(password):
    client, error = connect_client(password)
    if error:
        return error

    commands = {
        "hostname": "hostname",
        "os": "cat /etc/os-release | grep PRETTY_NAME | cut -d'\"' -f2",
        "kernel": "uname -a",
        "uptime": "uptime -p",
        "public_ip": "curl -s ifconfig.me 2>/dev/null || wget -qO- ifconfig.me 2>/dev/null || echo unknown",
        "disk": "df -h / | tail -1",
        "memory": "free -h | grep Mem",
        "cpu": "cat /proc/cpuinfo | grep 'model name' | head -1 | cut -d':' -f2",
    }

    data = {"server": client.safe_config()}
    stdout_lines = []
    try:
        for key, command in commands.items():
            success, message, stdout, stderr, exit_code = client.exec_command(command)
            value = stdout.strip() if success and exit_code == 0 and stdout.strip() else (stderr.strip() or message)
            data[key] = value
            stdout_lines.append(f"{key}: {value}")
    finally:
        client.close()

    return result_payload("服务器信息", True, "服务器信息获取完成", stdout="\n".join(stdout_lines), data=data)


def inspect_host_key():
    client = SSHClient(host_key_policy="reject")
    try:
        data = client.fetch_host_key_info()
        summary = "当前主机指纹已在 known_hosts 中。" if data.get("trusted") else "当前主机指纹尚未信任。"
        return result_payload("主机指纹检查", True, summary, data=data)
    except Exception as exc:
        return result_payload("主机指纹检查", False, f"获取主机指纹失败: {exc}")


def trust_host_key():
    client = SSHClient(host_key_policy="reject")
    try:
        data = client.trust_current_host_key()
        return result_payload("信任主机指纹", True, "已写入 known_hosts。", data=data)
    except Exception as exc:
        return result_payload("信任主机指纹", False, f"写入 known_hosts 失败: {exc}")


def run_conflict_check(password):
    client, error = connect_client(password)
    if error:
        return error

    results = []
    try:
        for title, command in CHECKS:
            results.append(run_check(client, title, command))
    finally:
        client.close()

    summary = build_summary(results)
    stdout_lines = [f"风险等级: {summary['risk']}", "", "结论:"]
    stdout_lines.extend(f"- {item}" for item in summary["findings"])
    stdout_lines.append("")
    stdout_lines.append("建议:")
    stdout_lines.extend(f"- {item}" for item in summary["suggestions"])

    return result_payload(
        "宝塔 / Nginx 冲突排查",
        True,
        f"排查完成，风险等级：{summary['risk']}",
        stdout="\n".join(stdout_lines),
        data={"summary": summary, "checks": results},
    )


def upload_directory(password, local_dir, remote_dir):
    local_dir = (local_dir or "").strip()
    remote_dir = (remote_dir or "").strip().replace("\\", "/")

    if not local_dir:
        return result_payload("目录上传", False, "请填写本地目录路径。")
    if not remote_dir:
        return result_payload("目录上传", False, "请填写远端目录路径。")

    local_path = Path(local_dir).expanduser().resolve()
    if not local_path.exists():
        return result_payload("目录上传", False, f"本地目录不存在: {local_path}")
    if not local_path.is_dir():
        return result_payload("目录上传", False, f"这不是目录: {local_path}")

    files = [item for item in local_path.rglob("*") if item.is_file()]
    if not files:
        return result_payload("目录上传", False, f"目录里没有可上传文件: {local_path}")

    if remote_dir != "/":
        remote_dir = remote_dir.rstrip("/")

    client, error = connect_client(password)
    if error:
        return error

    uploaded = []
    failed = []
    sftp = None
    try:
        sftp = client.client.open_sftp()
        client._ensure_remote_dir(sftp, remote_dir)
        for item in files:
            rel_path = item.relative_to(local_path).as_posix()
            remote_file = posixpath.join(remote_dir, rel_path) if remote_dir != "/" else f"/{rel_path}"
            client._ensure_remote_dir(sftp, posixpath.dirname(remote_file))
            try:
                sftp.put(str(item), remote_file)
                uploaded.append({"local": rel_path, "remote": remote_file})
            except Exception as exc:
                failed.append({"local": rel_path, "remote": remote_file, "error": str(exc)})
    finally:
        if sftp is not None:
            try:
                sftp.close()
            except Exception:
                pass
        client.close()

    ok = not failed
    summary = f"上传完成：成功 {len(uploaded)} 个，失败 {len(failed)} 个"
    stdout_lines = [
        f"本地目录: {local_path}",
        f"远端目录: {remote_dir}",
        f"总文件数: {len(files)}",
        f"成功: {len(uploaded)}",
        f"失败: {len(failed)}",
    ]

    if uploaded:
        stdout_lines.append("")
        stdout_lines.append("已上传（前 20 项）:")
        stdout_lines.extend(f"- {item['local']} -> {item['remote']}" for item in uploaded[:20])
        if len(uploaded) > 20:
            stdout_lines.append(f"- ... 其余 {len(uploaded) - 20} 项已省略")

    if failed:
        stdout_lines.append("")
        stdout_lines.append("失败项（前 20 项）:")
        stdout_lines.extend(f"- {item['local']}: {item['error']}" for item in failed[:20])
        if len(failed) > 20:
            stdout_lines.append(f"- ... 其余 {len(failed) - 20} 项已省略")

    return result_payload(
        "目录上传",
        ok,
        summary if ok else f"目录上传部分失败：成功 {len(uploaded)} 个，失败 {len(failed)} 个",
        stdout="\n".join(stdout_lines),
        data={
            "local_dir": str(local_path),
            "remote_dir": remote_dir,
            "total_files": len(files),
            "uploaded": uploaded[:50],
            "failed": failed[:50],
        },
    )


def build_terminal_command(command, current_dir):
    script = (
        f"cd -- {shlex.quote(current_dir)} || {{ printf '__WB_TERMINAL_PWD__=%s\\n' \"$PWD\"; exit 97; }}\n"
        f"{command}\n"
        "status=$?\n"
        "printf '\n__WB_TERMINAL_PWD__=%s\n' \"$PWD\"\n"
        "exit $status"
    )
    return f"bash -lc {shlex.quote(script)}"


def extract_terminal_cwd(stdout, fallback):
    marker = "__WB_TERMINAL_PWD__="
    lines = stdout.splitlines()
    new_lines = []
    new_cwd = fallback
    for line in lines:
        if line.startswith(marker):
            new_cwd = line[len(marker):].strip() or fallback
        else:
            new_lines.append(line)
    return "\n".join(new_lines).strip(), new_cwd


def run_terminal_command(password, command, current_dir):
    command = (command or "").strip()
    current_dir = (current_dir or TERMINAL_STATE.get("cwd") or "~").strip() or "~"
    if not command:
        return result_payload("Bash 命令行终端", False, "请填写要执行的 Bash 命令。")

    client, error = connect_client(password)
    if error:
        return error

    wrapped_command = build_terminal_command(command, current_dir)
    try:
        success, message, stdout, stderr, exit_code = client.exec_command(wrapped_command, timeout=300)
    finally:
        client.close()

    clean_stdout, next_cwd = extract_terminal_cwd(stdout, current_dir)
    TERMINAL_STATE["cwd"] = next_cwd
    append_terminal_history(current_dir, command, clean_stdout, stderr, exit_code)

    ok = success and exit_code == 0
    summary = f"命令执行完成，当前目录：{next_cwd}" if ok else guidance_for_host_key(stderr.strip() or message or f"退出码 {exit_code}")
    return result_payload(
        "Bash 命令行终端",
        ok,
        summary,
        stdout=clean_stdout,
        stderr=stderr,
        data={"exit_code": exit_code, "current_dir": next_cwd},
        command=command,
    )


@app.route("/")
def index():
    return render_page()


@app.route("/action", methods=["GET", "POST"])
def action():
    if request.method == "GET":
        params = request.args
    else:
        params = request.form
    operation = params.get("operation", "")
    password = params.get("password", "")
    form_data = params.to_dict(flat=True)

    if operation == "hostkey.inspect":
        result = inspect_host_key()
    elif operation == "hostkey.trust":
        result = trust_host_key()
    elif operation == "ssh.test":
        result = run_single_command("SSH 连接测试", "uname -a", password)
    elif operation == "server.info":
        result = collect_server_info(password)
    elif operation == "nginx.status":
        result = run_single_command("Nginx 状态", NGINX_ACTIONS["status"], password)
    elif operation == "check.conflict":
        result = run_conflict_check(password)
    elif operation == "nginx.run":
        action_name = params.get("nginx_action", "status")
        command = NGINX_ACTIONS.get(action_name)
        result = run_single_command(f"Nginx {action_name}", command, password) if command else result_payload("Nginx 操作", False, "无效的 Nginx 操作")
    elif operation == "service.run":
        service_name = params.get("service_name", "").strip()
        action_name = params.get("service_action", "status")
        template = SERVICE_ACTIONS.get(action_name)
        if not service_name:
            result = result_payload("服务管理", False, "请填写服务名称。")
        elif not template:
            result = result_payload("服务管理", False, "无效的服务动作。")
        else:
            result = run_single_command(f"服务管理: {service_name} {action_name}", template.format(service=service_name), password)
    elif operation == "upload.dir":
        result = upload_directory(password, params.get("local_dir", ""), params.get("remote_dir", ""))
    elif operation == "terminal.run":
        result = run_terminal_command(password, params.get("command", ""), params.get("terminal_cwd", ""))
    elif operation == "terminal.clear":
        clear_terminal_state()
        result = result_payload("Bash 命令行终端", True, "终端历史已清空，当前目录已重置为 ~。")
    else:
        result = result_payload("未知操作", False, f"不支持的操作: {operation}")

    log_action_to_console(operation, form_data, result)
    return render_page(result=result, form_data=form_data)



@app.route("/health")
def health():
    return {"ok": True, "server": server_config(), "terminal_cwd": TERMINAL_STATE.get("cwd", "~")}


def main():
    parser = argparse.ArgumentParser(description="cloud-server-ssh 本地 WebUI")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="监听端口，默认 8765")
    args = parser.parse_args()

    # 写入实际启动参数，供页面展示
    WEBUI_META["listen_host"] = args.host
    WEBUI_META["listen_port"] = args.port

    print(f"cloud-server-ssh WebUI 已启动: http://{args.host}:{args.port}")
    print("提示：密码只在当前请求中使用，不会写入 Config.json。")
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == "__main__":
    main()
