#!/usr/bin/env python3
"""Native LARP [larp-settings] v1 preset, export/import, and default-snapshot engine for Tuxlarp.

100% compatible with LarpCity's in-game F10 Export/Import format
(`crates/larp-hle/src/settings/share.rs`: `[larp-settings]` format=larp-settings, version=1)
and validates all 104 keys from `crates/larp-game/src/settings.rs`.
"""

from __future__ import annotations

import pathlib
import re
import shutil
import time
from typing import Iterable

DEFAULT_INI = pathlib.Path.home() / ".local/share/larp/data/7952987A/settings.ini"
USER_DEFAULT_SNAPSHOT = pathlib.Path.home() / ".config/tuxlarp/user-default-settings.ini"
PRESETS_DIR = pathlib.Path(__file__).resolve().parent / "presets"

KEY_LINE_RE = re.compile(r"^([A-Za-z0-9_]+)(\s*=\s*)(.*)$")
RESOLUTION_RE = re.compile(r"^(\d{3,4})x(\d{3,4})$")

# Machine-specific exclusions matching crates/larp-hle/src/settings/share.rs
EXCLUDED_KEYS = {"stream_budget", "card_budget"}
EXCLUDED_SUBSTRINGS = ("path", "folder", "dll", "device", "guid", "serial")

RENAMED_KEYS: dict[str, str] = {
    "lod_scale": "object_detail_distance",
    "tex_lod_scale_global": "texture_distance_all",
    "tex_lod_scale_mat_high": "texture_distance_high_mat",
    "tex_lod_scale_mat_med": "texture_distance_medium_mat",
    "tex_lod_scale_mat_low": "texture_distance_low_mat",
    "tex_lod_scale_buildings": "texture_distance_buildings",
    "tex_lod_scale_objects": "texture_distance_objects",
    "tex_lod_scale_hd": "texture_distance_hd_models",
    "tex_lod_scale_orphan_hd": "texture_distance_lone_hd",
    "tex_lod_scale_lod": "texture_distance_distant",
    "tex_lod_scale_slod1": "texture_distance_far_1",
    "tex_lod_scale_slod2": "texture_distance_far_2",
    "tex_lod_scale_slod3": "texture_distance_far_3",
    "tex_lod_scale_slod4": "texture_distance_far_4",
    "max_tex_upgrades_per_frame": "texture_upgrades_a_frame",
    "decoration_resolution_shift": "decoration_texture_shift",
    "manual_mip_bias": "texture_level_bias",
    "ped_max_texture_quality": "people_texture_limit",
    "ped_prop_max_texture_quality": "people_props_texture_limit",
    "vehicle_max_texture_quality": "vehicle_texture_limit",
    "weapon_max_texture_quality": "weapon_texture_limit",
}

PICTURE_KEYS: set[str] = {
    "language", "resolution", "frame_rate", "upscaler", "upscaler_mode",
    "upscaler_sharpening", "hud_placement", "hud_scale", "exposure",
    "frame_generation", "frame_generator", "reflex", "antilag2",
    "texture_detail", "nvapi_cvv", "first_person", "scaling_mode",
    "taa", "motion_blur", "motion_blur_limit", "motion_blur_scale",
    "gamma", "sync_interval",
}

SWITCH = ("off", "on")
QUALITY = ("low", "medium", "high", "ultra")
SCALE_STD = ("0.25", "0.5", "0.75", "1", "1.5", "2", "4")

# Complete schema from crates/larp-game/src/settings.rs (None = custom validator like resolution)
VALID_VALUES: dict[str, tuple[str, ...] | None] = {
    # [picture]
    "language": ("en", "de", "fr", "pl", "tr", "zh-CN", "zh-TW", "es", "pt-BR", "ru", "it"),
    "resolution": None,
    "frame_rate": ("30", "40", "60", "120", "240"),
    "upscaler": ("off", "dlss", "fsr", "dittosr"),
    "upscaler_mode": ("native", "ultra quality", "quality", "balanced", "performance", "ultra performance"),
    "upscaler_sharpening": ("off", "0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1"),
    "hud_placement": ("centered", "screen edges"),
    "hud_scale": ("50%", "75%", "100%", "125%", "150%"),
    "exposure": ("-2.0", "-1.5", "-1.0", "-0.75", "-0.5", "-0.25", "0.0", "+0.25", "+0.5", "+0.75", "+1.0", "+1.5", "+2.0"),
    "frame_generation": ("off", "2x", "3x", "4x", "5x", "6x"),
    "frame_generator": ("dlss", "fsr", "mvfg", "ditto"),
    "reflex": ("off", "on", "boost"),
    "antilag2": SWITCH,
    "texture_detail": ("full", "1 level down", "2 levels down"),
    "nvapi_cvv": SWITCH,
    "first_person": SWITCH,
    "scaling_mode": ("1/1", "1/2", "2/3", "3/4", "4/5", "5/6", "7/8", "9/10", "11/12", "14/15", "29/30"),
    "taa": ("0", "1", "2"),
    "motion_blur": SWITCH,
    "motion_blur_limit": ("4", "8", "12", "16", "24", "32"),
    "motion_blur_scale": ("0.25", "0.5", "0.75", "1", "1.5", "2"),
    "gamma": tuple(str(i) for i in range(31)),
    "sync_interval": ("1", "2", "3", "4"),
    # [untested]
    "desired_fps": ("30", "40", "60"),
    "directional_shadow_quality": QUALITY,
    "global_illumination_quality": QUALITY,
    "graphics_quality_preset": ("0", "1", "2", "3"),
    "lighting_quality": QUALITY,
    "local_shadow_quality": QUALITY,
    "mirror_quality": QUALITY,
    "particle_quality": QUALITY,
    "reflection_quality": QUALITY,
    "subsurface_scatter_quality": QUALITY,
    "tessellation": QUALITY,
    "texture_quality": QUALITY,
    "volumetrics_quality": QUALITY,
    "water_quality": QUALITY,
    "async_compute_enabled": SWITCH,
    "alpha_transmission": QUALITY,
    "bvh_quality": QUALITY,
    "damage_models_enabled": SWITCH,
    "decal_quality": QUALITY,
    "decoration_texture_shift": ("0", "1", "2", "3"),
    "deepsurface_quality": QUALITY,
    "directional_screen_space_shadow_quality": ("0", "1", "2", "3"),
    "fur_display_quality": QUALITY,
    "grass_lod": SCALE_STD,
    "hair_gpu_memory_budget": QUALITY,
    "hair_simulation_quality": QUALITY,
    "object_detail_distance": SCALE_STD,
    "texture_distance_all": SCALE_STD,
    "texture_distance_high_mat": ("0.0625", "0.125", "0.1875", "0.25", "0.375", "0.5", "1"),
    "texture_distance_medium_mat": ("0.125", "0.25", "0.375", "0.5", "0.75", "1", "2"),
    "texture_distance_low_mat": SCALE_STD,
    "texture_distance_buildings": SCALE_STD,
    "texture_distance_objects": SCALE_STD,
    "texture_distance_hd_models": SCALE_STD,
    "texture_distance_lone_hd": SCALE_STD,
    "texture_distance_distant": ("0.5", "1", "1.5", "2", "3", "4", "8"),
    "texture_distance_far_1": ("1", "2", "3", "4", "6", "8", "16"),
    "texture_distance_far_2": ("2", "4", "6", "8", "12", "16", "32"),
    "texture_distance_far_3": ("4", "8", "12", "16", "24", "32", "64"),
    "texture_distance_far_4": ("8", "16", "24", "32", "48", "64", "128"),
    "small_cull_threshold": ("0", "0.5", "1", "2", "4"),
    "texture_upgrades_a_frame": ("1", "2", "5", "10", "20", "40"),
    "texture_streaming_quality": QUALITY,
    "lens_flares_screen_res_div_exponent": ("0", "1", "2", "3", "4"),
    "people_texture_limit": QUALITY,
    "people_props_texture_limit": QUALITY,
    "pom_quality": QUALITY,
    "rt_directional_shadows": QUALITY,
    "rt_local_shadows": QUALITY,
    "rt_lod_light_shadows": SWITCH,
    "rt_dynamic_shadows": SWITCH,
    "shadow_alpha_shadow_quality": QUALITY,
    "shadow_alpha_tinted_shadows": SWITCH,
    "shadow_grass_shadows": QUALITY,
    "shadow_long_shadows": SWITCH,
    "shadow_particle_shadows": SWITCH,
    "shadow_soft_shadows": QUALITY,
    "sharpen_intensity": ("0", "0.25", "0.5", "0.75", "1", "1.25", "1.5", "2"),
    "ssro_sample_count": ("1", "2", "4", "8"),
    "transfer_queues_enabled": SWITCH,
    "tree_quality": QUALITY,
    "tree_tessellation_enabled": SWITCH,
    "imposter_quality": QUALITY,
    "vehicle_lod_bias": ("-1", "-0.5", "0", "0.5", "1"),
    "vehicle_texture_limit": QUALITY,
    "vehicle_hd_count": ("0", "1", "2", "3", "4", "6", "8"),
    "volumetrics_lighting_quality": QUALITY,
    "volumetrics_raymarch_resolution_unclamped": SWITCH,
    "water_lighting_quality": QUALITY,
    "water_reflection_res_x": ("256", "512", "1024", "2048"),
    "water_reflection_res_y": ("128", "256", "512", "1024"),
    "water_reflection_ssr": SWITCH,
    "water_simulation_quality": QUALITY,
    "water_surface_wave_sim_quality": QUALITY,
    "water_tessellation_quality": QUALITY,
    "weapon_texture_limit": QUALITY,
    "world_height_shadow_quality": ("0", "1", "2", "3"),
    "map_msaa": SWITCH,
    "vrs_enabled": SWITCH,
    "timecycle_quality": QUALITY,
    "texture_level_bias": ("-2", "-1", "-0.5", "0", "0.5", "1"),
}

BUILTIN_PRESETS: list[dict[str, str]] = [
    {
        "id": "rtx3060-sweetspot",
        "file": "rtx3060-sweetspot.ini",
        "title": "TuxLARP — Dengeli Görsel + FPS (Önerilen)",
        "subtitle": "12 GB VRAM ücretsiz doku artışı (high) + ağır ayna/sis/su/ikincil gölge kısılır",
        "summary": (
            "▲ ARTIRILANLAR (12 GB VRAM avantajı, ~0 ms GPU):\n"
            "  • Araç ve Silah doku limiti (Series S med/low → high)\n"
            "  • Doku akış kalitesi (low → high); Dekorasyon doku kaydırma (1 → 0)\n"
            "  • Karakter dokuları oyunun doğal ultra değerinde, doku netliği -1.5\n\n"
            "● GÜVENLE KORUNANLAR (Renk/parlama bozulmasını önler):\n"
            "  • Volumetrics (4), Water (4), Water Lighting, Subsurface Scattering, Alpha Transmission → default\n"
            "  • Global Illumination (RTGI), Güneş Gölgesi, Işıklandırma → default\n\n"
            "▼ KISILAN GÜVENLİ GPU YÜKLERİ:\n"
            "  • Ayna kalitesi (Series S high → low), Yumuşak gölge (high → medium)\n"
            "  • POM (med → low), Deep surface (high → low), Fur (med → low), Parçacık gölgesi (on → off)"
        ),
    },
    {
        "id": "rtx3060-max-fps",
        "file": "rtx3060-max-fps.ini",
        "title": "TuxLARP — Yüksek FPS (Akıcılık Odaklı)",
        "subtitle": "Keskin dokular (high) korunur; RTGI, RT gölge, BVH, SSRO (1) ve mesafeler hafifletilir",
        "summary": (
            "▲ KORUNAN ÜCRETSİZ NETLİK (12 GB VRAM):\n"
            "  • Karakter, Araç, Silah dokuları → high; Texture detail → full; Decal → high\n\n"
            "▼ MAKSİMUM FPS İÇİN HAFİFLETİLENLER:\n"
            "  • Global Illumination (RTGI), Güneş/Yerel gölge, Işıklandırma → low\n"
            "  • BVH kalitesi → low; RT hareketli gölgeler → off (hem GPU hem 6 çekirdekli CPU rahatlar)\n"
            "  • SSRO örnek sayısı → 1 (yarı yük); Su yansıma boyutu → 256×128\n"
            "  • Çim/Obje detay mesafesi → 0.75; Ayna, Sis, Su, Parçacık, Ağaç → low"
        ),
    },
    {
        "id": "rtx3060-visual",
        "file": "rtx3060-visual.ini",
        "title": "TuxLARP — Maksimum Görsel (12 GB+ VRAM Ultra)",
        "subtitle": "Ultra dokular + yüksek güneş gölgesi/ışık/ağaç; yalnızca gereksiz yükler temiz",
        "summary": (
            "▲ 12 GB VRAM ULTRA GÖRSEL:\n"
            "  • Karakter, Araç, Silah, Prop dokuları & Streaming & Decal → ultra\n"
            "  • Güneş gölgesi, Işıklandırma, Ağaç, Parçacık → high\n"
            "  • Yansıma, Subsurface Scattering, Yumuşak gölge, Su, Sis → medium\n\n"
            "▼ GÖRÜNMEZ GEREKSİZ YÜKLER TEMİZLENİR:\n"
            "  • NIS kapalı, Motion Blur kapalı, Parçacık gölgesi kapalı, Map MSAA kapalı, Lens flare 1/4"
        ),
    },
    {
        "id": "series-s-clean-default",
        "file": "series-s-clean-default.ini",
        "title": "Series S Temiz Varsayılan (Sadece Motor/DLSS)",
        "subtitle": "Tüm [untested] oyun içi grafik ayarlarını oyunun doğal Series S değerine döndürür",
        "summary": (
            "● TÜM [untested] AYARLARI → default (oyunun doğal Xbox Series S değerleri)\n"
            "● Sadece 60 FPS, DLSS, FG 2×, Reflex Boost, NIS off, Motion Blur off korunur."
        ),
    },
]


def is_excluded_key(key: str) -> bool:
    k = key.lower()
    if k in EXCLUDED_KEYS or k.endswith("_dir") or k.endswith("_id"):
        return True
    return any(sub in k for sub in EXCLUDED_SUBSTRINGS)


def looks_like_path(value: str) -> bool:
    return (":\\" in value) or (":/" in value) or value.startswith("\\\\") or value.startswith("/") or ("\\" in value)


def is_valid_resolution(val: str) -> bool:
    if val == "default":
        return True
    m = RESOLUTION_RE.match(val.lower())
    if not m:
        return False
    w, h = int(m.group(1)), int(m.group(2))
    return 640 <= w <= 7680 and 360 <= h <= 4320


def validate_kv(key: str, value: str) -> tuple[str | None, str | None]:
    """Return (canonical_key, canonical_value) or (None, reason) if skipped."""
    k = key.strip().lower()
    v = value.strip()
    if is_excluded_key(k) or looks_like_path(v):
        return None, "excluded"
    k = RENAMED_KEYS.get(k, k)
    if k not in VALID_VALUES:
        return None, "unknown"
    if v.lower() == "default":
        return k, "default"
    allowed = VALID_VALUES[k]
    if allowed is None:
        if k == "resolution" and is_valid_resolution(v):
            return k, v.lower()
        return None, "invalid"
    # Match exact or case-insensitive canonical choice text
    for choice in allowed:
        if v == choice or v.lower() == choice.lower():
            return k, choice
    return None, "invalid"


def parse_ini_settings(text: str) -> tuple[dict[str, str], list[str], str]:
    """Parse either [larp-settings] export INI or raw settings.ini ([picture]/[untested]).

    Returns (validated_kv, skipped_notes, format_kind).
    """
    text = text.lstrip("\ufeff")
    section = ""
    raw_pairs: list[tuple[str, str, str]] = []
    has_larp_header = False
    for raw in text.splitlines():
        line = re.split(r"[;#]", raw, maxsplit=1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            if section == "larp-settings":
                has_larp_header = True
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            raw_pairs.append((section, k.strip(), v.strip()))

    fmt = "larp-settings" if has_larp_header else "settings.ini"
    out: dict[str, str] = {}
    skipped: list[str] = []
    for sec, k, v in raw_pairs:
        if has_larp_header and sec not in ("settings", ""):
            continue
        ck, cv = validate_kv(k, v)
        if ck is not None and cv is not None:
            out[ck] = cv
        elif sec in ("settings", "picture", "untested", ""):
            skipped.append(f"{k}={v} ({cv})")
    return out, skipped, fmt


def read_current_ini(ini_path: pathlib.Path = DEFAULT_INI) -> dict[str, str]:
    if not ini_path.is_file():
        return {}
    vals, _, _ = parse_ini_settings(ini_path.read_text(encoding="utf-8", errors="ignore"))
    return vals


def render_larp_export(values: dict[str, str], comment: str = "") -> str:
    """Render 100% F10-compatible [larp-settings] v1 export INI."""
    lines = [
        "; LarpCity settings export (F10 menu & Tuxlarp). Share this file and import it with",
        "; F10 > Import settings (Picture tab; Display tab in the new look) or Tuxlarp.",
        "; Never in it: folders (pipeline cache), paths, DLLs, device names, memory budgets.",
    ]
    if comment:
        lines.append(f"; {comment}")
    lines.extend(["", "[larp-settings]", "format = larp-settings", "version = 1", "", "[settings]"])
    # Emit keys in canonical SETTINGS order
    for key in VALID_VALUES:
        if key in values:
            lines.append(f"{key} = {values[key]}")
    lines.append("")
    return "\n".join(lines)


def update_settings_ini(
    updates: dict[str, str],
    ini_path: pathlib.Path = DEFAULT_INI,
    preserve_keys: Iterable[str] = (),
    auto_snapshot: bool = True,
) -> list[tuple[str, str, str]]:
    """Apply validated updates cleanly in-place to settings.ini, preserving comments/LF."""
    preserve = set(preserve_keys)
    filtered = {k: v for k, v in updates.items() if k not in preserve}
    if not filtered:
        return []

    if auto_snapshot and ini_path.is_file() and not USER_DEFAULT_SNAPSHOT.is_file():
        save_user_default(ini_path)

    if not ini_path.is_file():
        ini_path.parent.mkdir(parents=True, exist_ok=True)
        pic = [f"{k} = {v}" for k, v in filtered.items() if k in PICTURE_KEYS]
        unt = [f"{k} = {v}" for k, v in filtered.items() if k not in PICTURE_KEYS]
        content = "[picture]\n" + "\n".join(pic) + "\n\n[untested]\n" + "\n".join(unt) + "\n"
        ini_path.write_text(content, encoding="utf-8")
        return [(k, "<new>", v) for k, v in filtered.items()]

    # Ensure legacy backup also exists
    legacy_bak = ini_path.with_name(ini_path.name + ".bak-before-quality")
    if not legacy_bak.is_file():
        shutil.copy2(ini_path, legacy_bak)

    raw = ini_path.read_text(encoding="utf-8", errors="replace")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines()
    seen: set[str] = set()
    changes: list[tuple[str, str, str]] = []
    out_lines: list[str] = []

    for line in lines:
        m = KEY_LINE_RE.match(line)
        if m:
            key, sep, old_val = m.group(1), m.group(2), m.group(3).strip()
            canon = RENAMED_KEYS.get(key.lower(), key.lower())
            if canon in filtered:
                seen.add(canon)
                new_val = filtered[canon]
                if old_val != new_val:
                    changes.append((canon, old_val, new_val))
                    out_lines.append(f"{canon}{sep}{new_val}")
                    continue
        out_lines.append(line)

    missing_pic = [k for k in filtered if k not in seen and k in PICTURE_KEYS]
    missing_unt = [k for k in filtered if k not in seen and k not in PICTURE_KEYS]

    if missing_pic:
        idx = next((i + 1 for i, l in enumerate(out_lines) if l.strip().lower() == "[picture]"), None)
        if idx is None:
            out_lines.extend(["", "[picture]"])
            idx = len(out_lines)
        for offset, k in enumerate(missing_pic):
            out_lines.insert(idx + offset, f"{k} = {filtered[k]}")
            changes.append((k, "<missing>", filtered[k]))

    if missing_unt:
        idx = next((i + 1 for i, l in enumerate(out_lines) if l.strip().lower() == "[untested]"), None)
        if idx is None:
            out_lines.extend(["", "[untested]"])
            idx = len(out_lines)
        for offset, k in enumerate(missing_unt):
            out_lines.insert(idx + offset, f"{k} = {filtered[k]}")
            changes.append((k, "<missing>", filtered[k]))

    if changes:
        ini_path.write_text(newline.join(out_lines) + newline, encoding="utf-8")
    return changes


def export_settings_file(dst_path: pathlib.Path, ini_path: pathlib.Path = DEFAULT_INI, comment: str = "") -> int:
    vals = read_current_ini(ini_path)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    dst_path.write_text(render_larp_export(vals, comment=comment), encoding="utf-8")
    return len(vals)


def import_settings_file(
    src_path: pathlib.Path,
    ini_path: pathlib.Path = DEFAULT_INI,
    preserve_keys: Iterable[str] = (),
) -> tuple[list[tuple[str, str, str]], list[str], str]:
    text = src_path.read_text(encoding="utf-8", errors="replace")
    vals, skipped, fmt = parse_ini_settings(text)
    if not vals:
        raise ValueError("Dosyada geçerli bir LARP ayarı bulunamadı")
    changes = update_settings_ini(vals, ini_path=ini_path, preserve_keys=preserve_keys)
    return changes, skipped, fmt


def save_user_default(ini_path: pathlib.Path = DEFAULT_INI) -> tuple[pathlib.Path, int]:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    cnt = export_settings_file(
        USER_DEFAULT_SNAPSHOT,
        ini_path=ini_path,
        comment=f"Tuxlarp kullanici varsayilan yedegi ({stamp})",
    )
    return USER_DEFAULT_SNAPSHOT, cnt


def restore_user_default(ini_path: pathlib.Path = DEFAULT_INI) -> tuple[list[tuple[str, str, str]], str]:
    if USER_DEFAULT_SNAPSHOT.is_file():
        changes, _, _ = import_settings_file(USER_DEFAULT_SNAPSHOT, ini_path=ini_path)
        return changes, USER_DEFAULT_SNAPSHOT.name
    legacy_bak = ini_path.with_name(ini_path.name + ".bak-before-quality")
    if legacy_bak.is_file():
        changes, _, _ = import_settings_file(legacy_bak, ini_path=ini_path)
        return changes, legacy_bak.name
    raise FileNotFoundError("Kayıtlı varsayılan yedek bulunamadı")


def apply_builtin_preset(
    preset_id: str,
    ini_path: pathlib.Path = DEFAULT_INI,
    preserve_mode_and_res: bool = True,
) -> tuple[list[tuple[str, str, str]], dict[str, str]]:
    meta = next((p for p in BUILTIN_PRESETS if p["id"] == preset_id), None)
    if meta is None:
        raise ValueError(f"Bilinmeyen preset: {preset_id}")
    preset_path = PRESETS_DIR / meta["file"]
    if not preset_path.is_file():
        raise FileNotFoundError(f"Preset dosyası eksik: {preset_path}")
    preserve = ("upscaler_mode", "resolution") if preserve_mode_and_res else ()
    changes, _, _ = import_settings_file(preset_path, ini_path=ini_path, preserve_keys=preserve)
    return changes, meta


def user_default_info() -> str | None:
    if USER_DEFAULT_SNAPSHOT.is_file():
        st = USER_DEFAULT_SNAPSHOT.stat()
        stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
        return f"Kayıtlı varsayılan: {stamp} ({USER_DEFAULT_SNAPSHOT.name})"
    legacy_bak = DEFAULT_INI.with_name(DEFAULT_INI.name + ".bak-before-quality")
    if legacy_bak.is_file():
        return f"İlk otomatik yedek mevcut ({legacy_bak.name})"
    return None
