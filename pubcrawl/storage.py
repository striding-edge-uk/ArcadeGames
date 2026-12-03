"""Persistent JSON storage.

* Desktop / Raspberry Pi: atomic writes to files (a power cut can't corrupt them).
* Browser (pygbag): the browser's localStorage, keyed by file name.
"""
import json
import os

from .platform_info import WEB


def _ls():
    import platform  # pygbag exposes the JS window object here
    return platform.window.localStorage


def read_json(path, default):
    try:
        if WEB:
            raw = _ls().getItem("pubcrawl:" + os.path.basename(path))
            return json.loads(str(raw)) if raw else default
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj, indent=2):
    try:
        if WEB:
            _ls().setItem("pubcrawl:" + os.path.basename(path), json.dumps(obj))
            return
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=indent)
        os.replace(tmp, path)
    except Exception as e:
        print("save failed:", path, e)
