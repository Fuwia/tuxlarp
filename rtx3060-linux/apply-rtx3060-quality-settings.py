#!/usr/bin/env python3
"""RTX 3060 12 GB GTA VI (LARP) settings.ini helper (Build v7).

Safely backs up ~/.local/share/larp/data/7952987A/settings.ini to
settings.ini.bak-before-quality on first run and updates only verified keys
while preserving all comments, formatting, line endings, and F10 compatibility.

Profiles:
  --profile quality       Apply Profile A (Quality-Sharp: 1280x720 -> 1920x1080)
  --profile balanced      Apply Profile B (Balanced-Sharp: 1120x624 -> 1920x1080)
  --profile performance   Apply Performance-Sharp (960x544 -> 1920x1080)
  --profile restore       Restore original settings.ini from settings.ini.bak-before-quality
  --set-mode <mode>       Update ONLY upscaler_mode (quality|balanced|performance) pre-launch
  --set KEY=VALUE         Safely update one validated quick-tweak key (with automatic backup)
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import sys

DEFAULT_INI = pathlib.Path.home() / ".local/share/larp/data/7952987A/settings.ini"
BACKUP_SUFFIX = ".bak-before-quality"

COMMON_SHARP_SETTINGS: dict[str, str] = {
    "resolution": "1920x1080",
    # Explicit 60 FPS cap so LARP_RESPECT_INI=1 never falls back to Series S's 30 FPS cap.
    "frame_rate": "60",
    "upscaler": "dlss",
    "upscaler_sharpening": "off",
    "frame_generation": "2x",
    "frame_generator": "dlss",
    # Reflex boost holds GPU clocks steady across brief CPU/menu dips (prevents P-state drops).
    "reflex": "boost",
    "antilag2": "off",
    "texture_detail": "full",
    "motion_blur": "off",
    # `default` restores GTA VI Series S's native sharp -1.5 mip bias (0 ms cost).
    "texture_level_bias": "default",
    # Zero-visual-loss GPU savings (all When::Now or Series S native defaults):
    "rt_lod_light_shadows": "off",
    "shadow_particle_shadows": "off",
    "shadow_alpha_tinted_shadows": "off",
    "lens_flares_screen_res_div_exponent": "2",
    "map_msaa": "off",
    "pom_quality": "low",
    "ssro_sample_count": "2",
    "volumetrics_lighting_quality": "low",
    "water_reflection_res_x": "512",
    "water_reflection_res_y": "256",
}

PROFILES: dict[str, dict[str, str]] = {
    "quality": {
        **COMMON_SHARP_SETTINGS,
        "upscaler_mode": "quality",
    },
    "balanced": {
        **COMMON_SHARP_SETTINGS,
        "upscaler_mode": "balanced",
    },
    "performance": {
        **COMMON_SHARP_SETTINGS,
        "upscaler_mode": "performance",
    },
}

ALLOWED_MODES = ("quality", "balanced", "performance")
ALLOWED_QUICK_TWEAKS: dict[str, tuple[str, ...]] = {
    "upscaler_mode": ALLOWED_MODES,
    "frame_rate": ("30", "40", "60", "120", "240", "default"),
    "frame_generation": ("off", "2x", "3x", "4x"),
    "reflex": ("off", "on", "boost"),
    "upscaler_sharpening": ("off", "0.1", "0.2", "0.3"),
    "texture_level_bias": ("default", "-2", "-1", "-0.5"),
    "motion_blur": ("off", "on"),
    "tree_tessellation_enabled": ("default", "off", "on"),
    "water_tessellation_quality": ("default", "low", "medium", "high"),
}
RESOLUTION_RE = re.compile(r"^(\d{3,4})x(\d{3,4})$")
KEY_LINE_RE = re.compile(r"^([A-Za-z0-9_]+)(\s*=\s*)(.*)$")


def is_valid_resolution(val: str) -> bool:
    if val == "default":
        return True
    m = RESOLUTION_RE.match(val)
    if not m:
        return False
    w, h = int(m.group(1)), int(m.group(2))
    return 640 <= w <= 7680 and 360 <= h <= 4320


def ensure_backup(ini_path: pathlib.Path) -> pathlib.Path:
    backup_path = ini_path.with_name(ini_path.name + BACKUP_SUFFIX)
    if not backup_path.exists():
        shutil.copy2(ini_path, backup_path)
        print(f"Backup created: {backup_path}")
    return backup_path


def update_ini(ini_path: pathlib.Path, updates: dict[str, str], dry_run: bool = False) -> list[str]:
    raw = ini_path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8")
    lines = text.splitlines()

    seen: set[str] = set()
    changes: list[str] = []
    out_lines: list[str] = []

    for line in lines:
        m = KEY_LINE_RE.match(line)
        if m and m.group(1) in updates:
            key, sep, old_val = m.group(1), m.group(2), m.group(3).strip()
            new_val = updates[key]
            seen.add(key)
            if old_val != new_val:
                changes.append(f"  {key}: {old_val} -> {new_val}")
            out_lines.append(f"{key}{sep}{new_val}")
        else:
            out_lines.append(line)

    missing = sorted(set(updates) - seen)
    if missing:
        raise RuntimeError(f"Expected keys not found in {ini_path}: {', '.join(missing)}")

    trailing_newline = eol if text.endswith(("\n", "\r")) else ""
    new_bytes = (eol.join(out_lines) + trailing_newline).encode("utf-8")

    if not dry_run and new_bytes != raw:
        tmp_path = ini_path.with_name(ini_path.name + ".tmp")
        tmp_path.write_bytes(new_bytes)
        tmp_path.replace(ini_path)

    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply RTX 3060 DLSS Quality/Balanced settings to LARP settings.ini")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--profile", choices=("quality", "balanced", "performance", "restore"), help="Full profile to apply or restore")
    group.add_argument("--set-mode", choices=ALLOWED_MODES, help="Update only upscaler_mode while keeping all other F10 tweaks")
    group.add_argument("--set", dest="set_kv", metavar="KEY=VALUE", help="Safely update one validated quick-tweak key (with backup)")
    parser.add_argument("--ini", type=pathlib.Path, default=DEFAULT_INI, help=f"Path to settings.ini (default: {DEFAULT_INI})")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without modifying settings.ini")
    parser.add_argument("--quiet", action="store_true", help="Suppress output when no changes are needed")
    args = parser.parse_args()

    quick_updates: dict[str, str] | None = None
    if args.set_kv is not None:
        if "=" not in args.set_kv:
            print(f"ERROR: expected KEY=VALUE, got: {args.set_kv}", file=sys.stderr)
            return 2
        k, v = (part.strip() for part in args.set_kv.split("=", 1))
        if k == "resolution":
            v = v.lower()
            if not is_valid_resolution(v):
                print(f"ERROR: unsupported resolution value: {v} (expected WxH e.g. 1920x1080 or default)", file=sys.stderr)
                return 2
        else:
            allowed = ALLOWED_QUICK_TWEAKS.get(k)
            if allowed is None or v not in allowed:
                print(f"ERROR: unsupported quick-tweak {k}={v}", file=sys.stderr)
                return 2
        quick_updates = {k: v}

    ini_path: pathlib.Path = args.ini
    if not ini_path.exists():
        if args.profile == "restore":
            print(f"ERROR: settings.ini not found: {ini_path}", file=sys.stderr)
            return 1
        if args.dry_run:
            print(f"[dry-run] Would create {ini_path} with profile={args.profile or args.set_mode or args.set_kv}")
            return 0
        ini_path.parent.mkdir(parents=True, exist_ok=True)
        updates = quick_updates if quick_updates is not None else ({"upscaler_mode": args.set_mode} if args.set_mode else PROFILES[args.profile])
        pic_keys = {
            "resolution", "frame_rate", "upscaler", "upscaler_mode", "upscaler_sharpening",
            "frame_generation", "frame_generator", "reflex", "antilag2", "texture_detail", "motion_blur",
        }
        lines = ["[picture]"]
        for k, v in updates.items():
            if k in pic_keys:
                lines.append(f"{k} = {v}")
        lines.append("")
        lines.append("[untested]")
        for k, v in updates.items():
            if k not in pic_keys:
                lines.append(f"{k} = {v}")
        lines.append("")
        ini_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"Created {ini_path} with {args.profile or args.set_mode or args.set_kv}")
        return 0

    backup_path = ini_path.with_name(ini_path.name + BACKUP_SUFFIX)

    if args.profile == "restore":
        if not backup_path.exists():
            print(f"ERROR: backup not found: {backup_path}", file=sys.stderr)
            return 1
        if args.dry_run:
            print(f"[dry-run] Would restore {ini_path} from {backup_path}")
            return 0
        shutil.copy2(backup_path, ini_path)
        print(f"Restored {ini_path} from {backup_path}")
        return 0

    if not args.dry_run:
        ensure_backup(ini_path)

    if quick_updates is not None:
        updates = quick_updates
        label = args.set_kv
    elif args.set_mode:
        updates = {"upscaler_mode": args.set_mode}
        label = f"mode={args.set_mode}"
    else:
        updates = PROFILES[args.profile]
        label = f"profile={args.profile}"

    changes = update_ini(ini_path, updates, dry_run=args.dry_run)
    prefix = "[dry-run] " if args.dry_run else ""
    if changes:
        print(f"{prefix}Updated {ini_path} ({label}):")
        for c in changes:
            print(c)
    elif not args.quiet:
        print(f"{prefix}No changes needed in {ini_path} ({label}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
