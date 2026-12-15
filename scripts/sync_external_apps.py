#!/usr/bin/env python3
"""Sync external app releases (e.g. HAU-Sticky-Notes) into ghub_catalog.json and README.md."""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
EXTERNAL_APPS_FILE = ROOT_DIR / "external_apps.json"
CATALOG_FILE = ROOT_DIR / "ghub_catalog.json"
README_FILE = ROOT_DIR / "README.md"


def format_size(bytes_size: int) -> str:
    size = float(bytes_size)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} GB"


def http_get_json(url: str, token: str | None = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "ghub-store-sync",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_store_readme(catalog: dict) -> str:
    hub = catalog.get("hub", {})
    hub_ver = hub.get("version", "1.0.0")
    hub_platforms = ", ".join([p.capitalize() for p in hub.get("platforms", {}).keys()]) or "Android, Windows"

    badge_beta = '[![Beta](https://img.shields.io/badge/Trạng_thái-Beta-f97316?style=flat-square)](#)'
    badge_stable = '[![Stable](https://img.shields.io/badge/Trạng_thái-Stable-10b981?style=flat-square)](#)'

    hub_tag = f"ghub-v{hub_ver}"
    hub_status = badge_beta if hub.get("is_beta", False) else badge_stable
    rows = [
        f"| **GHub** | {hub_platforms} | `v{hub_ver}` | {hub_status} | "
        f"[Tải GHub](https://github.com/truonggiangle1997/ghub_store/releases/tag/{hub_tag}) |"
    ]

    for app in catalog.get("apps", []):
        app_name = app.get("name", app.get("id"))
        platforms = ", ".join(
            [p.capitalize() for p in app.get("platforms", {}).keys() if p in ("android", "windows")]
        ) or "Android"

        ver = "1.0.0"
        if "android" in app.get("platforms", {}):
            ver = app["platforms"]["android"].get("version", "1.0.0")
        elif "windows" in app.get("platforms", {}):
            ver = app["platforms"]["windows"].get("version", "1.0.0")

        app_status = badge_beta if app.get("is_beta", False) else badge_stable
        rows.append(f"| **{app_name}** | {platforms} | `v{ver}` | {app_status} | Tải qua GHub |")

    table_content = (
        "| Ứng dụng | Nền tảng | Phiên bản | Trạng thái | Tải về |\n"
        "|:---|:---|:---:|:---:|:---:|\n"
        + "\n".join(rows)
        + "\n"
    )

    return f"""# GHub Store - Trung tâm Phân phối Ứng dụng

Kho lưu trữ phân phối và cập nhật ứng dụng tự động dành cho hệ sinh thái GHub.

> [!NOTE]
> Chỉ tải trực tiếp **GHub**, các ứng dụng còn lại được cài đặt và cập nhật tự động bên trong GHub.

## Ứng dụng khả dụng

{table_content}
## Metadata API
Endpoint lấy danh mục ứng dụng trực tiếp cho GHub:
```
https://raw.githubusercontent.com/truonggiangle1997/ghub_store/main/ghub_catalog.json
```
"""


def extract_release_metadata(release: dict, current_plat: dict, exe_name: str, token: str | None) -> dict | None:
    assets = release.get("assets", [])
    meta_asset = next((a for a in assets if a.get("name") == "ghub_release.json"), None)
    if meta_asset and meta_asset.get("browser_download_url"):
        try:
            meta = http_get_json(meta_asset["browser_download_url"], token=token)
            if isinstance(meta, dict) and meta.get("download_url") and meta.get("version"):
                return meta
        except Exception as exc:
            print(f"⚠️ Không đọc được ghub_release.json ({exc}), fallback sang release assets.")

    tag_name = str(release.get("tag_name", "")).strip()
    version = tag_name.lstrip("vV").strip()
    if not version:
        return None

    installer_asset = next(
        (a for a in assets if str(a.get("name", "")).lower().endswith(".exe")),
        None,
    ) or next(
        (a for a in assets if str(a.get("name", "")).lower().endswith(".zip")),
        None,
    )
    if not installer_asset:
        return None

    asset_name = installer_asset["name"]
    installer_type = "exe" if asset_name.lower().endswith(".exe") else "zip"
    cur_ver = str(current_plat.get("version", "")).strip()
    cur_code = int(current_plat.get("version_code", 0) or 0)
    next_code = cur_code if cur_ver == version and cur_code > 0 else cur_code + 1

    return {
        "exe_name": exe_name,
        "version": version,
        "version_code": next_code,
        "installer_type": installer_type,
        "download_url": installer_asset["browser_download_url"],
        "file_size": format_size(int(installer_asset.get("size", 0))),
        "changelog": (release.get("body") or f"• Cập nhật {version}").strip(),
    }


def sync() -> bool:
    if not EXTERNAL_APPS_FILE.exists() or not CATALOG_FILE.exists():
        print("ℹ️ Thiếu external_apps.json hoặc ghub_catalog.json.")
        return False

    external_cfg = json.loads(EXTERNAL_APPS_FILE.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    changed = False
    apps_by_id = {app.get("id"): app for app in catalog.get("apps", []) if isinstance(app, dict)}

    for entry in external_cfg.get("apps", []):
        app_id = entry["id"]
        repo = entry["repo"]
        platform = entry.get("platform", "windows")
        exe_name = entry.get("exe_name", f"{app_id}.exe")

        app_obj = apps_by_id.get(app_id)
        if not app_obj:
            print(f"⚠️ Không tìm thấy app '{app_id}' trong ghub_catalog.json, bỏ qua.")
            continue

        try:
            release = http_get_json(f"https://api.github.com/repos/{repo}/releases/latest", token=token)
        except urllib.error.HTTPError as exc:
            print(f"⚠️ Không lấy được release mới nhất cho {repo}: HTTP {exc.code}")
            continue
        except Exception as exc:
            print(f"⚠️ Lỗi kết nối tới {repo}: {exc}")
            continue

        plat_obj = app_obj.setdefault("platforms", {}).setdefault(platform, {})
        meta = extract_release_metadata(release, plat_obj, exe_name, token=token)
        if not meta:
            print(f"ℹ️ Release mới nhất của {repo} chưa có gói cài đặt hợp lệ.")
            continue

        new_ver = str(meta["version"]).strip()
        new_code = int(meta.get("version_code", 1))
        cur_code = int(plat_obj.get("version_code", 0) or 0)

        if new_code < cur_code:
            print(f"ℹ️ Bỏ qua {app_id}: version_code={new_code} nhỏ hơn hiện tại ({cur_code}).")
            continue

        updates = {
            "app_id": app_id,
            "exe_name": str(meta.get("exe_name") or exe_name),
            "version": new_ver,
            "version_code": new_code,
            "download_url": str(meta["download_url"]),
            "installer_type": str(meta.get("installer_type") or plat_obj.get("installer_type") or "exe"),
            "file_size": str(meta.get("file_size") or plat_obj.get("file_size") or ""),
            "changelog": str(meta.get("changelog") or plat_obj.get("changelog") or f"• Cập nhật v{new_ver}"),
        }
        if meta.get("sha256"):
            updates["sha256"] = str(meta["sha256"]).lower()

        is_diff = any(plat_obj.get(k) != v for k, v in updates.items()) or (
            app_obj.get("is_beta") != ("-beta" in new_ver.lower())
        )

        if is_diff:
            plat_obj.update(updates)
            app_obj["is_beta"] = "-beta" in new_ver.lower()
            changed = True
            print(f"✅ Đã đồng bộ {app_id} -> v{new_ver} (version_code={new_code})")
        else:
            print(f"ℹ️ {app_id} đã ở bản mới nhất v{new_ver} (version_code={new_code}).")

    if changed:
        CATALOG_FILE.write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        README_FILE.write_text(build_store_readme(catalog), encoding="utf-8")
        print("📝 Đã cập nhật ghub_catalog.json và README.md.")

    return changed


if __name__ == "__main__":
    try:
        sync()
    except Exception as exc:
        print(f"❌ Lỗi đồng bộ external apps: {exc}", file=sys.stderr)
        sys.exit(1)
