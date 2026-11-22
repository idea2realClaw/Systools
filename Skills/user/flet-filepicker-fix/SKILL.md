---
name: flet-filepicker-fix
description: Fix Flet 0.85 FilePicker timeout on desktop by creating the picker on demand instead of adding it to page.overlay. Use when a user reports "Timeout waiting for invoke method listener for FilePicker" while picking files.
agent_created: true
---

# Flet 0.85 FilePicker Timeout Fix

## Problem

In Flet 0.85, storing a `FilePicker` instance and adding it to `page.overlay`, then calling `await self.file_picker.pick_files(...)`, can cause a desktop timeout:

```
TimeoutException after 0:00:10.000000: Timeout waiting for invoke method listener for FilePicker(N).pick_files
```

## Solution

Create the `FilePicker` on demand and await the call directly. Do **not** add it to `page.overlay` and do **not** keep a persistent instance.

## Correct Pattern

```python
import flet as ft

async def pick_files_handler(e):
    files = await ft.FilePicker().pick_files(
        allow_multiple=True,
        file_type=ft.FilePickerFileType.CUSTOM,
        allowed_extensions=["txt", "epub", "pdf"],
    )
    if files:
        for f in files:
            print(f.name, f.path)
```

## Notes

- The event handler (`on_click`) must be `async def` because `pick_files()` is a coroutine.
- On Android, the picker uses the system's Storage Access Framework and usually does not require broad storage permissions.
- For Flet builds, add `--permissions photo_library` only if the app also needs direct photo access.
