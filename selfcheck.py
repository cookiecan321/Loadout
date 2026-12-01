"""逻辑层自检：不依赖 GUI，验证参数拆分、路径判断、启动报错与配置迁移。

运行：python selfcheck.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import config  # noqa: E402
import launcher  # noqa: E402
import winutil  # noqa: E402

# 配置目录指到临时目录，避免污染真实配置
config._cached_dir = tempfile.mkdtemp(prefix="sl_selfcheck_")

PASS = 0
FAIL = 0


def check(name: str, cond: bool, extra: str = ""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [OK]   {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {extra}")


def write_config(payload: dict):
    with open(config.config_path(), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)


print("1) 参数拆分 CommandLineToArgvW")
check("空参数", winutil.split_args("") == [])
check("单参数", winutil.split_args("--minimize-to-tray") == ["--minimize-to-tray"])
check(
    "带空格引号",
    winutil.split_args(r'-p "C:\a b\x.txt" --flag') == ["-p", r"C:\a b\x.txt", "--flag"],
    str(winutil.split_args(r'-p "C:\a b\x.txt" --flag')),
)

print("2) URL 协议识别")
check("steam", winutil.is_url("steam://rungameid/730"))
check("obs 协议", winutil.is_url("obs64://start"))
check("exe 不是 url", not winutil.is_url(r"D:\OBS\obs64.exe"))
check("盘符不是 url", not winutil.is_url("D:\\a\\b.exe"))

print("3) 路径校验")
check("空目标", not launcher.target_exists(""))
check("不存在的路径", not launcher.target_exists(r"D:\肯定不存在\x.exe"))
check("URL 视为有效", launcher.target_exists("steam://rungameid/1"))
tmp = os.path.join(tempfile.gettempdir(), "launcher_probe.txt")
with open(tmp, "w", encoding="utf-8") as fh:
    fh.write("x")
check("存在的文件", launcher.target_exists(tmp))

print("4) 启动失败场景的报错文案")
ok, msg, pid = launcher.start_item({"name": "空", "target": ""})
check("空路径返回失败", not ok and "路径" in msg, msg)
ok, msg, pid = launcher.start_item({"name": "x", "target": "steam://x", "mode": "admin"})
check("URL 不允许管理员", not ok and "管理员" in msg, msg)
ok, msg, pid = launcher.start_item({"name": "x", "target": tempfile.gettempdir(), "mode": "admin"})
check("文件夹不支持管理员", not ok and "文件夹" in msg, msg)
ok, msg, pid = launcher.start_item({"name": "x", "target": r"D:\没有这个文件.exe"})
check("不存在时给出原因", not ok and "路径不存在" in msg, msg)

print("5) 热键解析（不依赖 Qt 的部分）")
import hotkey  # noqa: E402

spec = hotkey.parse_hotkey("Ctrl+Alt+L")
check("Ctrl+Alt+L", spec == (hotkey.MOD_CONTROL | hotkey.MOD_ALT, ord("L")), str(spec))
spec = hotkey.parse_hotkey("Ctrl+Shift+F9")
check("Ctrl+Shift+F9", spec == (hotkey.MOD_CONTROL | hotkey.MOD_SHIFT, 0x78), str(spec))
check("非法格式", hotkey.parse_hotkey("随便写") is None)

print("6) 配置：v1 迁移到多场景")
write_config(
    {
        "version": 1,
        "settings": {"hotkey": "Ctrl+Alt+K", "hotkey_enabled": True},
        "items": [
            {"id": "a1", "name": "OBS", "target": r"D:\obs64.exe", "mode": "normal", "delay": 0},
            {"id": "a2", "name": "直播姬", "target": r"D:\b.exe", "mode": "admin", "delay": 2},
        ],
    }
)
cfg = config.load_config()
check("自动创建一个场景", len(cfg["scenes"]) == 1, str(len(cfg["scenes"])))
check("场景名默认「开播」", cfg["scenes"][0]["name"] == config.DEFAULT_SCENE_NAME)
check("两个程序都归入该场景", all(it["scene"] == cfg["scenes"][0]["id"] for it in cfg["items"]))
check("原有字段没丢（管理员/延迟）", cfg["items"][1]["mode"] == "admin" and cfg["items"][1]["delay"] == 2.0)
check("设置项保留", cfg["settings"]["hotkey"] == "Ctrl+Alt+K")
check("给出迁移提示", "升级" in cfg.get("_migrated", ""), cfg.get("_migrated", ""))
check("current_scene 指向有效场景", cfg["current_scene"] == cfg["scenes"][0]["id"])

print("7) 配置：场景引用失效时自动兜底")
scene1 = config.new_scene("甲", index=0)
scene2 = config.new_scene("乙", index=1)
write_config(
    {
        "version": 2,
        "settings": {},
        "scenes": [scene1, scene2],
        "current_scene": "不存在的场景",
        "items": [
            {"id": "b1", "name": "孤儿项", "target": "x.exe", "scene": "已删除的场景"},
            {"id": "b2", "name": "正常项", "target": "y.exe", "scene": scene2["id"]},
        ],
    }
)
cfg = config.load_config()
check("孤儿项归到第一个场景", cfg["items"][0]["scene"] == scene1["id"], cfg["items"][0]["scene"])
check("正常项的场景不变", cfg["items"][1]["scene"] == scene2["id"])
check("失效的 current_scene 被纠正", cfg["current_scene"] == scene1["id"], cfg["current_scene"])
check("场景名正确", [s["name"] for s in cfg["scenes"]] == ["甲", "乙"])

print("8) 配置：文件损坏时备份并回落默认")
with open(config.config_path(), "w", encoding="utf-8") as fh:
    fh.write("{ 这不是合法 json ")
cfg = config.load_config()
check("返回默认配置", cfg["scenes"] and cfg["items"] == [])
check("有错误提示", "备份" in cfg.get("_load_error", ""), cfg.get("_load_error", ""))
broken = [f for f in os.listdir(config.config_dir()) if ".broken-" in f]
check("生成了 .broken 备份文件", len(broken) == 1, str(broken))

print("9) 保存后重新加载一致")
before = len(cfg["scenes"])
cfg["scenes"].append(config.new_scene("新场景", index=2))
cfg["items"].append(config.normalize_item({"name": "N", "target": "n.exe"}, cfg["scenes"][0]["id"]))
ok, msg = config.save_config(cfg)
check("保存成功", ok, msg)
reloaded = config.load_config()
check("场景数一致", len(reloaded["scenes"]) == before + 1, str(len(reloaded["scenes"])))
check("程序数一致", len(reloaded["items"]) == 1, str(len(reloaded["items"])))
check("新场景名保留", reloaded["scenes"][-1]["name"] == "新场景")

os.remove(tmp)

print("10) 改名后自动接管旧配置")
sandbox = tempfile.mkdtemp(prefix="sl_rename_")
new_home = os.path.join(sandbox, "Loadout")
os.makedirs(new_home, exist_ok=True)
old_home = os.path.join(sandbox, "StreamLauncher", "config")
os.makedirs(old_home, exist_ok=True)
legacy_payload = {
    "version": config.CONFIG_VERSION,
    "scenes": [config.new_scene("开播", index=0)],
    "items": [],
    "settings": {},
}
legacy_payload["items"].append(
    config.normalize_item(
        {"name": "老配置里的程序", "target": r"D:\a.exe"}, legacy_payload["scenes"][0]["id"]
    )
)
with open(os.path.join(old_home, "launcher.json"), "w", encoding="utf-8") as fh:
    json.dump(legacy_payload, fh, ensure_ascii=False)

original_base = config.base_dir
original_cached = config._cached_dir
try:
    config._cached_dir = None
    config.base_dir = lambda: new_home  # type: ignore[assignment]
    taken = config.config_dir()
    moved = os.path.join(taken, "launcher.json")
    check("旧配置被搬到新目录", os.path.isfile(moved), taken)
    check("旧配置仍然保留（可回退）", os.path.isfile(os.path.join(old_home, "launcher.json")))
    if os.path.isfile(moved):
        with open(moved, encoding="utf-8") as fh:
            data = json.load(fh)
        names = [it["name"] for it in data["items"]]
        check("程序清单完整搬过来", names == ["老配置里的程序"], str(names))
finally:
    config.base_dir = original_base
    config._cached_dir = original_cached

print(f"\n结果：通过 {PASS} 项，失败 {FAIL} 项")
sys.exit(1 if FAIL else 0)
