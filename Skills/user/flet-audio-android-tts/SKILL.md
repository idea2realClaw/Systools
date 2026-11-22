---
name: flet-audio-android-tts
description: Flet (0.85.x) 安卓 APK 中用 flet_audio.Audio 做 TTS 连续朗读（顺序播放）时"只有第一段出声、后续段落永久静音"的修复方案。当用户报告 flet_audio 安卓第二段不发音、on_loaded 不触发、Audio 控件复用/换源静音、或需要 TTS 整本连续播，使用此 Skill。也覆盖 flet_audio 的 APK 打包要点（--source-packages flet_audio）与 bytes 模式避坑。
agent_created: true
---

# Flet Audio Android TTS 连续朗读（顺序播放）修复

## Problem

在 Flet (0.85.x) 安卓 APK 中用 `flet_audio.Audio` 做 TTS 连续朗读时，**只有第一段出声，后续段落永久静音**，`on_loaded` 事件对第 2 段及以后永不触发。桌面端（Windows）正常，问题仅限安卓。

BookReader 从 v1.0.30 一路踩到 v1.0.45 才彻底解决，本 Skill 是血泪经验的固化。

## Root Cause（核心根因）

1. flet_audio 的 dart 端 `AudioService` **每个 Audio 控件对应一个原生 `AudioPlayer`**。
2. `on_loaded(loaded)` 事件只在 `await _applySource()`（内部 `player.setSourceBytes(bytes)`）**成功完成后**才触发。一旦抛异常 → `on_loaded` 永不触发 → 控件静音。
3. **ServiceRegistry refcount 死结**：`unregister_services()` 用引用计数清理旧服务（min_refs=4），但 `self._services` 列表自身持有引用 → 旧 player **永不被 dispose** → 新 player 抢占同一原生资源冲突 → `setSourceBytes` 抛异常 → `on_loaded` 永不触发。这就是"第二个 player 永远静音"的死墙。
4. **`release()` 是毒药**：换 src 前调 `release()` 会撕碎 player，导致安卓 `setSourceBytes` 异常。

## ❌ 已验证无效的方案（不要重复踩坑）

| 方案 | 版本 | 结果 |
|------|------|------|
| 复用单控件换 src（base64） | v1.0.41 | dart `_applySource` 对换源静默失败，on_loaded 不重触发 |
| ping-pong 双缓冲双文件交替 | v1.0.41 | 本质仍是复用换源，同样失效 |
| 每段新建独立 Audio 控件 | v1.0.42 | registry 3→5，旧 player 赖着不释放，新 player 仍冲突 → 静音 |
| 强制从 `page._services._services` 弹出旧 audio 逼 dart dispose | v1.0.43 | 脆弱，仍不稳 |
| 整本 concat 成单 mp3 单次播放 | v1.0.44 | **可行但太慢**——合成整本书前置耗时过长，UX 差，被否决 |

## ✅ 生效方案（v1.0.45 金标准）

**单 Audio 控件 + `on_state_change` COMPLETED 事件链 + 不 release 直接换 src + 播放中预合成下一句。**

核心原则：
- 全书**只创建 1 个 Audio 控件**，全程复用。
- 用 `on_state_change` 监听 `AudioState.COMPLETED` 驱动"播下一段"。
- 切句**只做三件事**：`audio.src = 新base64; audio.update(); audio.play()` —— **绝不调用 `release()`**。
- 首段等 `on_loaded`（8s 超时则直接 `play()` 仍播）。
- 后续段不硬等，直接换源播放，0.5s 后查 `position > 0` 做诊断。
- **边播边转**：当前句播放期间并行合成下一句，零预处理延迟。

### TTS 时序参考（决定架构）
- Edge TTS（+20% 语速）合成一句 ≈ **1s**（可与播放并行）。
- 1.2x 播放一句 ≈ **2–3.3s**。
- → 顺序播放 + 预合成 = 零等待，UX 最佳。

## Correct Pattern（可直接套用的骨架）

```python
import asyncio
import flet_audio as fa

try:
    from flet_audio.types import AudioState
except Exception:
    AudioState = None  # 导入失败退化为字符串比较

async def play_sequential(page, segments, stop_event, on_seg_start=None):
    """segments: List[bytes] 每段已合成好的 mp3 bytes（base64 或原始 bytes 均可）"""
    loaded = asyncio.Event()
    completed = asyncio.Event()

    def _on_state_change(e):
        s = e.data  # flet_audio 中 e.data 是状态名字符串
        if s == "loaded":
            loaded.set()
        elif s == "completed":
            completed.set()

    audio = fa.Audio(src=segments[0], autoplay=False,
                     on_state_change=_on_state_change)
    page.overlay.append(audio)
    page.update()

    # 首段：等 on_loaded（超时仍播）
    audio.play()
    try:
        await asyncio.wait_for(loaded.wait(), timeout=8.0)
    except asyncio.TimeoutError:
        audio.play()

    for i in range(1, len(segments)):
        await completed.wait()
        completed.clear()
        if stop_event and stop_event.is_set():
            break
        if on_seg_start:
            on_seg_start(i)            # 驱动进度保存 / 翻页 / 高亮
        # ★ 关键：仅换 src，绝不 release
        audio.src = segments[i]
        audio.update()
        audio.play()
        await asyncio.sleep(0.5)
        pos = audio.get_current_position()   # 诊断：pos > 0 说明换源成功出声

    audio.pause()
    page.overlay.remove(audio)
    page.update()
```

> **注意**：`e.data` 在 flet_audio 中是状态名字符串（`"playing" | "paused" | "stopped" | "completed" | "loaded"`）。`AudioState` 枚举的 `.value` 与之对应。若 `from flet_audio.types import AudioState` 失败，直接用字符串 `"completed"` / `"loaded"` 比较即可（代码里已做空值守卫）。

## CI 构建要点（APK 必须把 dart 原生包打进去）

- `flet build apk --source-packages flet_audio`（**正确** —— 让 serious-python 把 flet_audio 的 dart 子包 + audioplayers 打进 APK）。
- **不是** `--include-packages`（那是别的用途，不会打包 dart 原生代码，资料里写的 `--include-packages flet_audio` 是错的）。
- `requirements.txt` 必须含 `flet_audio`。
- 验证 APK 含原生音频：`unzip -l build/apk/*.apk | grep -i audioplayers`，或检查 `classes.dex` 含 `xyz.luan.audioplayers.AudioplayersPlugin`。
- `pyproject.toml` 保留 `[tool.flet.flutter.dependencies] flet_audio = "*"`（flet 0.85.3 不直读，但作文档兼容保留）。

## 验证清单（用户装 APK 后看日志确认修复）

1. 第 2 句日志出现 `换 src 播段N，hash=...`（hash 与段 0 不同）。
2. 段 1 `position > 0`（换源成功、出声）。
3. 出现 `audio on_state_change: completed`（COMPLETED 链触发）。
4. 若段 1 `position == 0` 仍静音 → 自动回退 concat 兜底（`整本拼 mp3 单 player 播放` 模式，已验证可行，仅慢）。

## 关联坑位（同属 flet_audio 安卓）

- **`~` 路径解析**：安卓上 `os.path.expanduser('~')` 返回 `/data`（系统根，无权写）→ 用 `FLET_APP_STORAGE_DATA` / `FLET_APP_STORAGE_TEMP` 环境变量拿 app 私有目录（见 BookReader `paths.py`）。
- **本地 mp3 必须用 bytes 模式**：安卓上 `setSourceDeviceFile(path)` 抛 `PlatformException (MEDIA_ERROR_UNKNOWN)` → 必须读文件为 bytes 后 `audio.src = mp3_bytes`（不是路径！）。详见 flet_audio Android bytes 模式记录。
- **不要 sleep 硬等整段播完**：用事件链（COMPLETED）驱动，避免阻塞 asyncio 事件循环。
