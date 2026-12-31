#!/usr/bin/env python3
"""Publish Countertop25 to GitHub Pages via gh REST API (no local git binary needed)."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OWNER = "Ivanzitus"
REPO = "countertop25"
DESCRIPTION = "Countertop25 — Automated AI Kitchen & Coffee Affiliate Engine (Under $25 Tier, Zero-Cost GitHub Pages)"

SKIP_PARTS = {"dist", "__pycache__", ".git", ".pytest_cache"}
SKIP_FILES = {".env", ".DS_Store"}


def run_gh(args: list[str], stdin_data: bytes | None = None, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(
        ["gh", *args],
        input=stdin_data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        out = proc.stdout.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"gh {' '.join(args)} failed ({proc.returncode}): {err or out}")
    return proc


def gh_json(args: list[str], payload: dict[str, Any] | None = None, check: bool = True) -> Any:
    stdin = json.dumps(payload).encode("utf-8") if payload is not None else None
    full_args = list(args)
    if payload is not None:
        full_args.extend(["--input", "-"])
    proc = run_gh(full_args, stdin_data=stdin, check=check)
    raw = proc.stdout.decode("utf-8", errors="replace").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def collect_project_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        if rel.name in SKIP_FILES or rel.suffix == ".pyc":
            continue
        files.append(path)
    return files


def ensure_repo() -> str:
    check = run_gh(["api", f"repos/{OWNER}/{REPO}"], check=False)
    if check.returncode == 0:
        info = json.loads(check.stdout.decode("utf-8"))
        branch = info.get("default_branch", "main")
        print(f"[deploy_github] Repository {OWNER}/{REPO} exists (branch={branch}).")
        return branch

    print(f"[deploy_github] Creating public repository {OWNER}/{REPO}...")
    info = gh_json(
        [
            "api",
            "-X",
            "POST",
            "user/repos",
            "-f",
            f"name={REPO}",
            "-f",
            f"description={DESCRIPTION}",
            "-F",
            "private=false",
            "-F",
            "auto_init=true",
        ]
    )
    time.sleep(2.5)
    return info.get("default_branch", "main")


def push_tree_commit(branch: str) -> str:
    ref_info = gh_json(["api", f"repos/{OWNER}/{REPO}/git/ref/heads/{branch}"])
    parent_sha = ref_info["object"]["sha"]

    commit_info = gh_json(["api", f"repos/{OWNER}/{REPO}/git/commits/{parent_sha}"])
    base_tree_sha = commit_info["tree"]["sha"]

    files = collect_project_files()
    print(f"[deploy_github] Uploading {len(files)} files as git blobs...")
    tree_entries = []
    for path in files:
        rel_posix = path.relative_to(ROOT).as_posix()
        raw_bytes = path.read_bytes()
        encoded = base64.b64encode(raw_bytes).decode("ascii")
        blob = gh_json(
            ["api", "-X", "POST", f"repos/{OWNER}/{REPO}/git/blobs"],
            payload={"content": encoded, "encoding": "base64"},
        )
        mode = "100755" if rel_posix.endswith(".py") else "100644"
        tree_entries.append(
            {
                "path": rel_posix,
                "mode": mode,
                "type": "blob",
                "sha": blob["sha"],
            }
        )

    new_tree = gh_json(
        ["api", "-X", "POST", f"repos/{OWNER}/{REPO}/git/trees"],
        payload={"base_tree": base_tree_sha, "tree": tree_entries},
    )
    new_commit = gh_json(
        ["api", "-X", "POST", f"repos/{OWNER}/{REPO}/git/commits"],
        payload={
            "message": "feat: launch Countertop25 affiliate engine, AI pipeline, and GitHub Pages",
            "tree": new_tree["sha"],
            "parents": [parent_sha],
        },
    )
    gh_json(
        ["api", "-X", "PATCH", f"repos/{OWNER}/{REPO}/git/refs/heads/{branch}"],
        payload={"sha": new_commit["sha"], "force": False},
    )
    print(f"[deploy_github] Updated {branch} -> {new_commit['sha'][:8]}")
    return new_commit["sha"]


def enable_pages() -> None:
    for attempt in range(2):
        proc = run_gh(
            ["api", "-X", "POST", f"repos/{OWNER}/{REPO}/pages", "-f", "build_type=workflow"],
            check=False,
        )
        if proc.returncode == 0:
            print("[deploy_github] GitHub Pages enabled (build_type=workflow).")
            return
        msg = (proc.stderr + proc.stdout).decode("utf-8", errors="replace")
        if "already exists" in msg.lower() or "409" in msg:
            print("[deploy_github] GitHub Pages already enabled.")
            # Ensure build_type=workflow
            run_gh(
                ["api", "-X", "PUT", f"repos/{OWNER}/{REPO}/pages", "-f", "build_type=workflow"],
                check=False,
            )
            return
        if attempt == 0:
            time.sleep(3)
            continue
        raise RuntimeError(f"Failed to enable GitHub Pages: {msg.strip()}")


def main() -> None:
    branch = ensure_repo()
    push_tree_commit(branch)
    enable_pages()
    print(f"[deploy_github] Done. Repo: https://github.com/{OWNER}/{REPO}")
    print(f"[deploy_github] Live URL (once Actions finishes): https://{OWNER.lower()}.github.io/{REPO}/")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[deploy_github] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
