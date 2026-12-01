"""版本号与仓库地址的唯一来源。

发布新版只改这里：程序显示的版本、安装包版本、检查更新指向的仓库，
全都从这一个文件读，不会再出现「exe 是 1.1 但安装包还是 1.0」的情况。
"""

from __future__ import annotations

APP_NAME = "Loadout"
APP_VERSION = "1.0.0"

# ★ 上传到 GitHub 之前，把这里改成 <你的 GitHub 用户名>/Loadout
#   例如 "zhangsan/Loadout"。检查更新走这个地址的公开 Release。
GITHUB_REPO = "cookiecan321/Loadout"

GITHUB_URL = f"https://github.com/{GITHUB_REPO}"
RELEASES_URL = f"{GITHUB_URL}/releases"
LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

# 仓库地址还没改时，检查更新直接告诉用户原因，而不是报一个看不懂的 404
REPO_CONFIGURED = "your-name/" not in GITHUB_REPO
