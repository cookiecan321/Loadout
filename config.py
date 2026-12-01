"""配置读写：场景（分组）模型、v1→v2 自动迁移、原子落盘、损坏自动备份。"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid

APP_NAME = "Loadout"
# 改名前的名字，用于把老配置自动搬过来（用户已经配好的场景不能丢）
LEGACY_APP_NAMES = ("StreamLauncher",)
CONFIG_VERSION = 2

DEFAULT_SCENE_NAME = "开播"

# 场景主题色轮转使用，视觉上彼此区分度足够高
SCENE_ACCENTS = [
    "#7C5CFF",  # 紫
    "#22D3EE",  # 青
    "#F472B6",  # 粉
    "#34D399",  # 绿
    "#FBBF24",  # 琥珀
    "#60A5FA",  # 蓝
    "#FB7185",  # 珊瑚
    "#A78BFA",  # 淡紫
]

_cached_dir: str | None = None


def base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _migrate_legacy_config(target_dir: str) -> None:
    """把旧名字下的配置搬到新目录。只在目标目录还没有配置时执行一次。

    找两处：新版程序同级的 StreamLauncher\\config\\、以及 %APPDATA%\\StreamLauncher。
    只复制不删除，老目录留着当备份，出问题还能倒回去。
    """
    target = os.path.join(target_dir, "launcher.json")
    if os.path.exists(target):
        return

    sibling = os.path.dirname(base_dir())  # 新版程序所在目录的上一级
    appdata = os.environ.get("APPDATA") or ""

    candidates = []
    for name in LEGACY_APP_NAMES:
        candidates.append(os.path.join(sibling, name, "config", "launcher.json"))
        if appdata:
            candidates.append(os.path.join(appdata, name, "launcher.json"))
            candidates.append(os.path.join(appdata, name, "config", "launcher.json"))

    for old in candidates:
        if not os.path.isfile(old):
            continue
        try:
            with open(old, "rb") as src:
                data = src.read()
            if not data.strip():
                continue
            with open(target, "wb") as dst:
                dst.write(data)
            return
        except OSError:
            continue


def config_dir() -> str:
    """优先使用程序目录下的 config/，不可写时回落到 %APPDATA%。"""
    global _cached_dir
    if _cached_dir:
        return _cached_dir
    candidate = os.path.join(base_dir(), "config")
    try:
        os.makedirs(candidate, exist_ok=True)
        probe = os.path.join(candidate, ".write_test")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
        _cached_dir = candidate
    except OSError:
        fallback = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
        os.makedirs(fallback, exist_ok=True)
        _cached_dir = fallback
    _migrate_legacy_config(_cached_dir)
    return _cached_dir


def config_path() -> str:
    return os.path.join(config_dir(), "launcher.json")


def session_path() -> str:
    """记录本次运行启动过的进程，供「一键关闭」使用。"""
    return os.path.join(config_dir(), "session.json")


# ---------------------------------------------------------------- 场景


def new_scene(name: str = "新场景", accent: str | None = None, index: int = 0) -> dict:
    return {
        "id": uuid.uuid4().hex,
        "name": name,
        "accent": accent or SCENE_ACCENTS[index % len(SCENE_ACCENTS)],
    }


def normalize_scene(raw: dict, index: int) -> dict:
    scene = new_scene(index=index)
    scene["id"] = raw.get("id") or scene["id"]
    name = str(raw.get("name") or "").strip()
    scene["name"] = name or f"场景 {index + 1}"
    accent = str(raw.get("accent") or "").strip()
    if accent.startswith("#") and len(accent) in (7, 9):
        scene["accent"] = accent
    return scene


def scene_by_id(scenes: list[dict], scene_id: str) -> dict | None:
    for scene in scenes:
        if scene.get("id") == scene_id:
            return scene
    return None


# ---------------------------------------------------------------- 启动项


def new_item(name: str = "", target: str = "", scene_id: str = "") -> dict:
    return {
        "id": uuid.uuid4().hex,
        "name": name,
        "target": target,
        "args": "",
        "cwd": "",
        "mode": "normal",  # normal | admin
        "delay": 0.0,       # 启动前等待秒数
        "enabled": True,
        "scene": scene_id,  # 所属场景 id
    }


ITEM_DEFAULTS = new_item()


def normalize_item(raw: dict, default_scene: str = "") -> dict:
    """补齐缺失字段，保证 v1 配置或手工改坏的配置也能加载。"""
    item = dict(ITEM_DEFAULTS)
    item["id"] = raw.get("id") or uuid.uuid4().hex
    for key in ("name", "target", "args", "cwd"):
        value = raw.get(key)
        item[key] = str(value) if value is not None else ""
    item["mode"] = "admin" if raw.get("mode") == "admin" else "normal"
    try:
        item["delay"] = max(0.0, float(raw.get("delay") or 0))
    except (TypeError, ValueError):
        item["delay"] = 0.0
    item["enabled"] = bool(raw.get("enabled", True))
    item["scene"] = str(raw.get("scene") or default_scene)
    return item


# ---------------------------------------------------------------- 整体配置


def default_config() -> dict:
    scene = new_scene(DEFAULT_SCENE_NAME, index=0)
    return {
        "version": CONFIG_VERSION,
        "settings": {
            "hotkey": "Ctrl+Alt+L",
            "hotkey_enabled": True,
            "minimize_after_launch": True,
            "close_to_tray": False,
            "check_update": True,
            "window_geometry": "",
        },
        "scenes": [scene],
        "current_scene": scene["id"],
        "items": [],
    }


def load_config() -> dict:
    path = config_path()
    data = default_config()
    if not os.path.exists(path):
        return data
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict):
            raise ValueError("配置文件根节点不是对象")
    except (OSError, ValueError) as exc:
        # 损坏时备份原文件，避免用户配置被直接覆盖丢失
        backup = f"{path}.broken-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(path, backup)
        except OSError:
            pass
        data["_load_error"] = f"配置文件读取失败（{exc}），已备份为 {os.path.basename(backup)}，已恢复默认配置。"
        return data

    # ---- 设置项：只接受已知键，未知键丢弃
    if isinstance(raw.get("settings"), dict):
        for key, value in raw["settings"].items():
            if key in data["settings"]:
                data["settings"][key] = value

    # ---- 场景：v1 配置没有 scenes 字段，自动建一个并把已有启动项归进去
    scenes_raw = raw.get("scenes")
    scenes: list[dict] = []
    if isinstance(scenes_raw, list):
        for index, item in enumerate(scenes_raw):
            if isinstance(item, dict):
                scenes.append(normalize_scene(item, index))
    migrated = ""
    if not scenes:
        scene = new_scene(DEFAULT_SCENE_NAME, index=0)
        scenes = [scene]
        if raw.get("items"):
            migrated = f"已升级到多场景版本，原有 {len(raw['items'])} 个启动项都放进了「{DEFAULT_SCENE_NAME}」场景。"

    # ---- 启动项
    default_scene = scenes[0]["id"]
    raw_items = raw.get("items")
    items: list[dict] = []
    if isinstance(raw_items, list):
        for item in raw_items:
            if isinstance(item, dict):
                items.append(normalize_item(item, default_scene))

    # ---- 场景引用校验：指向已不存在场景的启动项，归到第一个场景
    valid_ids = {scene["id"] for scene in scenes}
    for item in items:
        if item["scene"] not in valid_ids:
            item["scene"] = default_scene

    data["scenes"] = scenes
    data["items"] = items
    current = str(raw.get("current_scene") or "")
    data["current_scene"] = current if current in valid_ids else default_scene
    if migrated:
        data["_migrated"] = migrated
    return data


def save_config(data: dict) -> tuple[bool, str]:
    """原子写入：先写临时文件再替换，避免断电导致配置全废。"""
    path = config_path()
    payload = {
        "version": CONFIG_VERSION,
        "settings": data.get("settings", {}),
        "scenes": data.get("scenes", []),
        "current_scene": data.get("current_scene", ""),
        "items": data.get("items", []),
    }
    tmp = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True, ""
    except OSError as exc:
        return False, f"保存配置失败：{exc}"


# ---------------------------------------------------------------- 运行期会话


def load_session() -> dict:
    try:
        with open(session_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"entries": []}


def save_session(entries: list[dict]) -> None:
    try:
        with open(session_path(), "w", encoding="utf-8") as fh:
            json.dump({"entries": entries}, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass
