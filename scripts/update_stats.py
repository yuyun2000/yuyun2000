#!/usr/bin/env python3
"""Refresh the project table and profile stats in README.md.

Reads repository metadata straight from the GitHub API and rewrites the
marked sections of README.md, so the page never depends on a third-party
badge service (the previous github-readme-stats cards broke).

Usage:
    GITHUB_TOKEN=... python3 scripts/update_stats.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

OWNER = "yuyun2000"
README = Path(__file__).resolve().parent.parent / "README.md"

# Repos shown on the profile page, with the description shown next to them.
PROJECTS: list[tuple[str, str]] = [
    ("SpeechDenoiser", "实时语音降噪，ONNX 推理，可跑在端侧"),
    ("m5doc_mcp", "M5Stack 官方文档的 MCP 服务器"),
    ("M5Stack-Skills", "M5Stack 的 Agent Skills 集合（UIFlow2 / 嵌入式 UI / 固件检索）"),
    ("m5stack-schematics-text", "M5Stack 系列原理图的文本化描述，便于检索与复用"),
    ("sd15-to-ax8850-deploy", "Stable Diffusion 1.5 转换并部署到 AX8850"),
    ("m5log", "AX 系列 NPU 开发踩坑记录"),
    ("onnx-infer_time-app", "Android 端 ONNX 模型推理耗时测量"),
    ("tensorflow-kws", "超轻量关键词唤醒模型，一分钟录音即可训练"),
]

STATS_START = "<!-- STATS:START -->"
STATS_END = "<!-- STATS:END -->"
PROJECTS_START = "<!-- PROJECTS:START -->"
PROJECTS_END = "<!-- PROJECTS:END -->"
API = "https://api.github.com"


def get(path: str) -> dict | None:
    url = f"{API}{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "yuyun2000-profile-readme",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                print(f"warn: {path} not found", file=sys.stderr)
                return None
            if exc.code in (403, 429):
                time.sleep(2 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}")


def replace_section(text: str, start: str, end: str, body: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"markers {start} / {end} not found in README.md")
    return pattern.sub(f"{start}\n{body.strip()}\n{end}", text, count=1)


def main() -> None:
    readme = README.read_text(encoding="utf-8")

    rows: list[str] = []
    latest = ""
    for repo, desc in PROJECTS:
        data = get(f"/repos/{OWNER}/{repo}")
        if data is None:
            rows.append(f"| [**{repo}**](https://github.com/{OWNER}/{repo}) | {desc} | — | — | — |")
            continue
        lang = data.get("language") or "—"
        pushed = (data.get("pushed_at") or "")[:10]
        latest = max(latest, pushed)
        rows.append(
            f"| [**{repo}**]({data['html_url']}) | {desc} | {lang} | "
            f"**{data['stargazers_count']}** | {pushed} |"
        )

    table = "\n".join(
        ["| 项目 | 说明 | 语言 | Stars | 最近更新 |", "| --- | --- | --- | :---: | :---: |", *rows]
    )

    user = get(f"/users/{OWNER}") or {}
    stats = (
        f"**{user.get('public_repos', '—')}** 个公开仓库 · "
        f"**{user.get('followers', '—')}** followers · "
        f"最近活动 {latest or '—'} · 数据由 GitHub Actions 每日刷新"
    )

    readme = replace_section(readme, STATS_START, STATS_END, stats)
    readme = replace_section(readme, PROJECTS_START, PROJECTS_END, table)
    README.write_text(readme, encoding="utf-8")
    print("README.md updated")


if __name__ == "__main__":
    main()
