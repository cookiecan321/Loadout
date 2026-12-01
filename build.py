"""一键打包：图标 → PyInstaller → 便携版 zip → NSIS 安装包。

本机跑 `python build.py`，GitHub Actions 也跑同一份脚本，
这样「我电脑上打的包」和「Release 里的包」结构完全一致。

没有装 NSIS 也能跑，只是跳过安装包（便携版仍然产出）。
找不到 NSIS 时可以把它的 Bin 目录加到 PATH，或用环境变量 MAKENSIS 指过去。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(BASE, "dist")
BUILD = os.path.join(BASE, "build")
APP_DIR = os.path.join(DIST, "Loadout")
GUIDE = os.path.join(BASE, "README.md")

sys.path.insert(0, BASE)
import appmeta  # noqa: E402

# GitHub Actions 的 Windows runner 默认按 cp1252 输出，打印中文会直接
# UnicodeEncodeError 把打包带崩（本地是中文系统看不出来）。
# 这里强制把标准输出切到 UTF-8；万一失败也只用替换字符，绝不让日志挂掉构建。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def step(text: str) -> None:
    print(f"\n=== {text}", flush=True)


def run(cmd: list[str]) -> None:
    print("  $ " + " ".join(cmd), flush=True)
    # 子进程（appicon.py / PyInstaller）也强制 UTF-8，否则在英文 Windows 上
    # 它们打印中文时会以 cp1252 编码失败，而父进程这边看不出原因。
    child_env = dict(os.environ)
    child_env["PYTHONUTF8"] = "1"
    child_env["PYTHONIOENCODING"] = "utf-8"
    subprocess.run(cmd, cwd=BASE, check=True, env=child_env)


def human(size: int) -> str:
    return f"{size / 1048576:.1f} MB"


def version_tuple(text: str) -> tuple[int, int, int, int]:
    nums = [int(n) for n in "".join(c if c.isdigit() else " " for c in text).split()]
    while len(nums) < 4:
        nums.append(0)
    return tuple(nums[:4])  # type: ignore[return-value]


def write_version_file() -> str:
    """给 exe 写入版本资源，右键属性里能看到版本号和版权。"""
    major, minor, patch, build = version_tuple(appmeta.APP_VERSION)
    path = os.path.join(BUILD, "version_info.txt")
    os.makedirs(BUILD, exist_ok=True)
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({major}, {minor}, {patch}, {build}),
    prodvers=({major}, {minor}, {patch}, {build}),
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '080404B0',
        [StringStruct('CompanyName', '{appmeta.APP_NAME}'),
         StringStruct('FileDescription', '{appmeta.APP_NAME} 一键启动器'),
         StringStruct('FileVersion', '{appmeta.APP_VERSION}'),
         StringStruct('InternalName', '{appmeta.APP_NAME}'),
         StringStruct('LegalCopyright', 'Copyright (C) 2026 {appmeta.APP_NAME}'),
         StringStruct('OriginalFilename', '{appmeta.APP_NAME}.exe'),
         StringStruct('ProductName', '{appmeta.APP_NAME}'),
         StringStruct('ProductVersion', '{appmeta.APP_VERSION}')])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


def find_makensis() -> str | None:
    candidates = [
        os.environ.get("MAKENSIS", ""),
        shutil.which("makensis") or "",
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\NSIS\makensis.exe"),
        os.path.expandvars(r"%TEMP%\nsis\nsis-3.11\Bin\makensis.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def make_zip() -> str:
    target = os.path.join(DIST, "Loadout.zip")
    if os.path.exists(target):
        os.remove(target)
    return shutil.make_archive(os.path.join(DIST, "Loadout"), "zip", DIST, "Loadout")


def main() -> int:
    ver = appmeta.APP_VERSION
    print(f"打包 {appmeta.APP_NAME} v{ver}")

    step("1/5 生成图标")
    run([sys.executable, "appicon.py"])

    step("2/5 PyInstaller 打包")
    version_file = write_version_file()
    run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--windowed",
            "--name",
            appmeta.APP_NAME,
            "--icon",
            "app.ico",
            "--version-file",
            version_file,
            "main.py",
        ]
    )

    step("3/5 放入使用说明")
    if os.path.isfile(GUIDE):
        shutil.copy2(GUIDE, os.path.join(APP_DIR, "使用说明.md"))
    else:
        print("  [跳过] 没找到 README.md")

    step("4/5 打便携版 zip")
    zip_path = make_zip()
    print(f"  → {zip_path}  {human(os.path.getsize(zip_path))}")

    step("5/5 生成安装包")
    makensis = find_makensis()
    setup_path = os.path.join(DIST, f"Loadout-Setup-{ver}.exe")
    if not makensis:
        print("  [跳过] 没找到 NSIS。装一个（https://nsis.sourceforge.io/Download）")
        print("         或把 makensis.exe 所在目录加入 PATH / 设置环境变量 MAKENSIS。")
    else:
        run([makensis, f"/DAPP_VERSION={ver}", "/V2", os.path.join("installer", "Loadout.nsi")])
        if os.path.isfile(setup_path):
            print(f"  → {setup_path}  {human(os.path.getsize(setup_path))}")

    print("\n完成：")
    print(f"  便携版：{os.path.join(APP_DIR, 'Loadout.exe')}")
    if os.path.isfile(setup_path):
        print(f"  安装包：{setup_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
