#!/usr/bin/env python3
"""Tuxlarp v2 — Native 3-Tab GTK4 + Libadwaita launcher, tweaker & A/B analyzer for LARP (RTX 3060 Linux).

Tabs (Adw.ViewSwitcher + Adw.ViewStack):
1. Başlat:
   - Runtime Sürümü switcher: v1.3.0-rc.1 Build v6 (new) <-> v1.2.6-rc.2 Build v3 (old backup) <-> custom.
   - DLSS Mode picker (Quality 1280x720 / Balanced 1120x624 / Performance 960x544) with LARP_RESPECT_INI=1
     so settings.ini & F10 stay 100% unlocked (avoiding live #3064 mid-game resets).
   - One-click Auto-Setup (SHA-256 verified v1.3.0-linux-rc.1 FULL zip + atomic Build v6 overlay).
   - Live hardware/runtime health checks & expandable output/analysis log.
2. Ayarlar:
   - In-App settings.ini Quick Tweaks (live read, auto-backup to settings.ini.bak-before-quality,
     comments/LF & F10 preserved, automatically disabled while game is running):
     Frame Generation, NVIDIA Reflex, Upscaler Sharpening (NIS), Texture Level Bias, Motion Blur,
     plus Apply Profile & Restore Backup.
   - Hardware & Runtime Switches (MFG Unlocker, Ampere Shader Opt, NVIDIA Ampere GPU Fast-Path
     HOST_FLOAT + NATIVE16, 16 GB RAM Guard, CPU Prep Telemetry), Paths, 16 GB Kernel Tune & Desktop Shortcut.
3. Ölçüm & Önbellek:
   - A/B Benchmark Comparison: compares two logs from work/ab-runs/*.log + ~/.local/share/larp/play.log
     via analyze-run.py --json in a background thread with pure-gameplay delta table & green/red indicators.
   - Safe Cache Inspector (100% READ-ONLY): background-thread disk scan of ~/.cache/larp/ (pipelines/ +
     per-blobs-* breakdown, gl-shader-cache/, shaders/, dstorage/, images/) + Open Folder (ZERO delete buttons).
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

APP_ID = "com.cukdev.Tuxlarp"
APP_TITLE = "Tuxlarp"

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import settings_presets  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parent
CONFIG_DIR = pathlib.Path.home() / ".config" / "tuxlarp"
CONFIG_PATH = CONFIG_DIR / "config.json"
DEFAULT_RUNTIME_DIR = pathlib.Path.home() / ".local" / "share" / "tuxlarp" / "runtime"
LARP_DATA_DIR = pathlib.Path.home() / ".local" / "share" / "larp"
LARP_CACHE_DIR = pathlib.Path.home() / ".cache" / "larp"
SETTINGS_INI = LARP_DATA_DIR / "data" / "7952987A" / "settings.ini"
PLAY_LOG = LARP_DATA_DIR / "play.log"

V130_RELEASE_BASE = "https://github.com/larpcity/larp/releases/download/v1.3.0-linux-rc.1"
V130_FULL_ZIP = "larp-v1.3.0-linux-rc.1-linux-FULL.zip"
V130_FULL_ZIP_SHA256 = "188635e022ecaf763aa71d76ed272aac515723ae9dcdf79df28dac782daf9bdf"
V130_SHA256_TXT = "sha256.txt"

V130_RUNTIME_CANDIDATE = REPO_ROOT.parent / "v130-3060linux-runtime"
RC2_RUNTIME_CANDIDATE = REPO_ROOT.parent / "rc2-3060linux-runtime"
AB_RUNS_CANDIDATES = [
    REPO_ROOT.parent / "ab-runs",
    REPO_ROOT / "work" / "ab-runs",
]

RUNTIME_PROFILES: list[tuple[str, str, str]] = [
    ("v130", "v1.3.0-rc.1 — Build v8 — GPU Fast-Path (Yeni)", "HOST_FLOAT + NATIVE16 açık, #3883/#3887/#3832/#3720 + CPU/VRAM paketi"),
    ("rc2", "v1.2.6-rc.2 — Build v3 (Eski Yedek)", "Tek tıkla eski kararlı sürüme dönüş (Fast-Path otomatik kapalı)"),
    ("custom", "Özel Runtime Klasörü", "Ayarlar sekmesinden belirlenen klasör"),
]

DLSS_MODES: list[tuple[str, str, str]] = [
    ("quality", "DLSS Quality — 1280×720 → 1080p", "En net görüntü (önerilen)"),
    ("balanced", "DLSS Balanced — 1120×624 → 1080p", "Netlik ve FPS dengesi"),
    ("performance", "DLSS Performance — 960×544 → 1080p", "En yüksek temel FPS"),
]

CONSOLE_PROFILES: list[tuple[str, str, str]] = [
    ("series-s", "Xbox Series S (önerilen)", "RTX 3060 12 GB için ideal iç ayarlar ve VRAM kullanımı"),
    ("series-x", "Xbox Series X (ağır)", "Daha yüksek iç ayar/VRAM yükü; düşük çözünürlükte deneysel"),
]

RESOLUTION_PRESETS: list[tuple[str, str]] = [
    ("1920x1080", "1920×1080 (1080p — önerilen)"),
    ("1664x936", "1664×936 (936p — resmi oyun çözünürlüğü)"),
    ("1600x900", "1600×900 (900p — ekstra FPS)"),
    ("1366x768", "1366×768 (768p)"),
    ("1280x720", "1280×720 (720p — yüksek FPS)"),
    ("2560x1080", "2560×1080 (Ultrawide 21:9)"),
    ("2560x1440", "2560×1440 (1440p)"),
    ("3440x1440", "3440×1440 (UWQHD 21:9)"),
    ("3840x2160", "3840×2160 (4K)"),
    ("default", "Varsayılan (default)"),
    ("custom", "Özel (aşağıdan WxH girin)"),
]
RESOLUTION_RE = re.compile(r"^(\d{3,4})x(\d{3,4})$")

# In-app settings.ini quick tweaks: (key, title, subtitle, [(value, label), ...])
QUICK_TWEAK_SPECS: list[tuple[str, str, str, list[tuple[str, str]]]] = [
    (
        "frame_generation",
        "Frame Generation (DLSS FG)",
        "Streamline + MFG Unlocker kare üretimi (RTX 3060 için 2x önerilir)",
        [("off", "Kapalı (off)"), ("2x", "2× (önerilen)"), ("3x", "3×"), ("4x", "4×")],
    ),
    (
        "reflex",
        "NVIDIA Reflex",
        "Giriş gecikmesi ve GPU boost saat koruması (boost P-state düşüşünü önler)",
        [("boost", "Açık + Boost (önerilen)"), ("on", "Açık (on)"), ("off", "Kapalı (off)")],
    ),
    (
        "upscaler_sharpening",
        "Upscaler Sharpening (NIS)",
        "Preset K üzerinde kalibresiz HDR haleleri önlemek için 'off' önerilir (-0,27 ms)",
        [("off", "Kapalı (off — önerilen)"), ("0.1", "0.1 (hafif)"), ("0.2", "0.2"), ("0.3", "0.3")],
    ),
    (
        "texture_level_bias",
        "Texture Level Bias (Doku Netliği)",
        "Series S varsayılanı (-1.5) zaten keskindir; -0.5 dokuları bulanıklaştırır",
        [("default", "Varsayılan (-1.5 — önerilen)"), ("-2", "-2.0 (ekstra keskin)"), ("-1", "-1.0"), ("-0.5", "-0.5 (daha yumuşak)")],
    ),
    (
        "motion_blur",
        "Motion Blur (Hareket Bulanıklığı)",
        "Sürüşte keskin görüntü ve FG temizliği için 'off' önerilir",
        [("off", "Kapalı (off — önerilen)"), ("on", "Açık (on)")],
    ),
    (
        "tree_tessellation_enabled",
        "Ağaç Tessellation (tree_tessellation_enabled)",
        "İsteğe bağlı: 1080p'de fark edilmesi zor ağaç kabuğu tessellation maliyeti",
        [("default", "Varsayılan (default)"), ("off", "Kapalı (off — ekstra GPU payı)"), ("on", "Açık (on)")],
    ),
    (
        "water_tessellation_quality",
        "Su Tessellation (water_tessellation_quality)",
        "İsteğe bağlı: su yüzeyi donanım tessellation düzeyi",
        [("default", "Varsayılan (default)"), ("low", "Düşük (low — ekstra GPU payı)"), ("medium", "Orta (medium)"), ("high", "Yüksek (high)")],
    ),
]

# Updated replacement shaders from Build v2 + v3/v4/v5/v6 (34 total)
CUSTOM_DXIL_HASHES = [
    # Build v2: shadow fixes (#3121, #2941, #3096, #3958)
    "002e93a6cc2aa355", "07c93bfb77fecebb", "0e64f14fae060d04", "191ecaed66eea3b1",
    "96ccb14ef981fd85", "b1eb5db361c10621", "c07823591d4c66c0", "dbdbf36298727135",
    # Build v3+: RT force-opaque, atomic strip, ScreenProbes & QuadReadLaneAt fixes (#3813, #995, #521)
    "08e50a381bf0a55d", "0f9382de73901605", "0fa0a1fcb90a8d21", "17829ac71aab4e8d",
    "2561af9577c47289", "306e8053bb5c7b83", "3592426e3e9142d8", "36f04a4ed0ad1d9b",
    "381ef16494cc782d", "3adb6fc86da11a5b", "3d121c93c7f9a057", "41d9434155880e8a",
    "6d7fe7745ab9c6d8", "8e5d070d8d4793ea", "9ac4b1d124bf5473", "a1b20bc47e3c9597",
    "a74a0746279f960d", "aeb93e0888250bd3", "afeea48bbb9913ad", "b58eb3ca6ee46427",
    "be59cd593738e557", "ca91c1392fd098a4", "d5f6125b52723fc9", "e8c962358d862e3f",
    "f22a76fcb967ee59", "f76abe011ea678b3",
]


def atomic_copy(src: pathlib.Path, dst: pathlib.Path) -> None:
    """Atomically replace dst so a running Wine/larp.exe process is never broken."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".new")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def fmt_bytes(n: int) -> str:
    if n >= 1 << 30:
        return f"{n / (1 << 30):.2f} GiB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MiB"
    if n >= 1 << 10:
        return f"{n / (1 << 10):.1f} KiB"
    return f"{n} B"


def dir_size_bytes(path: pathlib.Path) -> tuple[int, int]:
    """Read-only recursive byte & file count using os.scandir (never follows symlinks)."""
    total = 0
    files = 0
    stack = [path]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(pathlib.Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                            files += 1
                    except OSError:
                        pass
        except OSError:
            pass
    return total, files


def detect_game_exe() -> str:
    candidates = [
        pathlib.Path.home() / "Games/Grand Theft Auto VI/Grand Theft Auto VI/game/game_scarlett_master.exe",
        pathlib.Path.home() / "Games/Grand Theft Auto VI/game/game_scarlett_master.exe",
        pathlib.Path.home() / "Games/GTA6/game/game_scarlett_master.exe",
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return ""


def runtime_dir_for_profile(profile: str, fallback: str = "") -> str:
    if profile == "v130":
        if V130_RUNTIME_CANDIDATE.is_dir():
            return str(V130_RUNTIME_CANDIDATE)
        return str(DEFAULT_RUNTIME_DIR)
    if profile == "rc2":
        return str(RC2_RUNTIME_CANDIDATE)
    return fallback or str(DEFAULT_RUNTIME_DIR)


def infer_runtime_profile(path_str: str) -> str:
    if not path_str:
        return "v130"
    p = pathlib.Path(path_str)
    if p == V130_RUNTIME_CANDIDATE or p == DEFAULT_RUNTIME_DIR or "v130" in p.name:
        return "v130"
    if p == RC2_RUNTIME_CANDIDATE or "rc2-3060linux" in p.name:
        return "rc2"
    return "custom"


def detect_runtime_dir() -> tuple[str, str]:
    for profile, p in (
        ("v130", V130_RUNTIME_CANDIDATE),
        ("v130", REPO_ROOT / "runtime"),
        ("v130", DEFAULT_RUNTIME_DIR),
        ("rc2", RC2_RUNTIME_CANDIDATE),
        ("custom", REPO_ROOT),
    ):
        if (p / "bin" / "larp.exe").is_file() and (p / "linux" / "run.sh").is_file():
            return profile, str(p)
    if V130_RUNTIME_CANDIDATE.is_dir():
        return "v130", str(V130_RUNTIME_CANDIDATE)
    if RC2_RUNTIME_CANDIDATE.is_dir():
        return "rc2", str(RC2_RUNTIME_CANDIDATE)
    return "v130", str(DEFAULT_RUNTIME_DIR)


def detect_proton_dir() -> str:
    compat = pathlib.Path.home() / ".local/share/Steam/compatibilitytools.d"
    if compat.is_dir():
        ge_dirs = sorted(
            [d for d in compat.iterdir() if d.is_dir() and d.name.startswith("GE-Proton11-")],
            key=lambda d: d.name,
            reverse=True,
        )
        for d in ge_dirs:
            if any(k in d.name for k in ("11-17", "11-18", "11-19", "11-20")):
                return str(d)
        latest = compat / "Proton-GE Latest"
        if latest.exists():
            return str(latest)
        if ge_dirs:
            return str(ge_dirs[0])
    return str(compat / "GE-Proton11-17-x86_64")


def load_config() -> dict[str, Any]:
    det_profile, det_runtime = detect_runtime_dir()
    defaults: dict[str, Any] = {
        "config_version": 8,
        "mode": "quality",
        "console_profile": "series-s",
        "graphics_preset": "rtx3060-sweetspot",
        "runtime_profile": det_profile,
        "game_exe": detect_game_exe(),
        "runtime_dir": det_runtime,
        "proton_dir": detect_proton_dir(),
        "mfg_unlocker": True,
        "ampere_shader_opt": True,
        "gpu_fast_path": True,
        "ram16_guard": True,
        "prep_profile": True,
    }
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                had_profile = "runtime_profile" in saved
                old_ver = int(saved.get("config_version", 0) or 0)
                defaults.update(saved)
                if not had_profile and V130_RUNTIME_CANDIDATE.is_dir():
                    defaults["runtime_profile"] = "v130"
                    defaults["runtime_dir"] = str(V130_RUNTIME_CANDIDATE)
                elif not had_profile:
                    defaults["runtime_profile"] = infer_runtime_profile(str(defaults.get("runtime_dir", "")))
                # One-time Build v8 migration: enable GPU Fast-Path by default (user can still turn OFF anytime)
                if old_ver < 8:
                    defaults["gpu_fast_path"] = True
                    defaults["config_version"] = 8
        except Exception:
            pass
    if not defaults.get("game_exe"):
        defaults["game_exe"] = detect_game_exe()
    if not defaults.get("runtime_dir"):
        defaults["runtime_profile"], defaults["runtime_dir"] = det_profile, det_runtime
    if not defaults.get("proton_dir"):
        defaults["proton_dir"] = detect_proton_dir()
    return defaults


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def check_rebar_mib() -> int | None:
    try:
        out = subprocess.check_output(["nvidia-smi", "-q"], text=True, stderr=subprocess.DEVNULL, timeout=4)
        m = re.search(r"BAR1 Memory Usage\s*\n\s*Total\s*:\s*(\d+)\s*MiB", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return None


def read_ini_values() -> tuple[dict[str, str], bool]:
    has_bak = SETTINGS_INI.with_name(SETTINGS_INI.name + ".bak-before-quality").is_file()
    vals: dict[str, str] = {}
    if not SETTINGS_INI.is_file():
        return vals, has_bak
    try:
        for line in SETTINGS_INI.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*(.+?)\s*$", line)
            if m:
                vals[m.group(1)] = m.group(2)
    except Exception:
        pass
    return vals, has_bak


def parse_env_file(path: pathlib.Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.is_file():
        return env
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        val = v.strip().strip('"').strip("'")
        m = re.fullmatch(r"\$\{([A-Za-z0-9_]+):-([^}]*)\}", val)
        if m:
            val = os.environ.get(m.group(1)) or m.group(2)
        env[k.strip()] = val
    return env


def discover_ab_logs() -> list[tuple[str, pathlib.Path]]:
    """Collect available gameplay logs (newest first) from work/ab-runs/ and play.log."""
    entries: list[tuple[float, str, pathlib.Path]] = []
    seen: set[pathlib.Path] = set()
    if PLAY_LOG.is_file() and PLAY_LOG.stat().st_size > 0:
        rp = PLAY_LOG.resolve()
        seen.add(rp)
        entries.append((PLAY_LOG.stat().st_mtime + 1e9, "play.log (Aktif / Son Oturum)", PLAY_LOG))
    for cand in AB_RUNS_CANDIDATES:
        if not cand.is_dir():
            continue
        for p in cand.glob("*.log"):
            try:
                rp = p.resolve()
                if rp in seen or p.stat().st_size == 0:
                    continue
                seen.add(rp)
                entries.append((p.stat().st_mtime, p.name, p))
            except OSError:
                pass
    entries.sort(key=lambda item: item[0], reverse=True)
    return [(label, path) for _, label, path in entries]


def status_icon(level: str) -> Gtk.Image:
    mapping = {
        "ok": ("emblem-ok-symbolic", "success"),
        "warn": ("dialog-warning-symbolic", "warning"),
        "err": ("dialog-error-symbolic", "error"),
    }
    icon_name, css = mapping.get(level, ("dialog-information-symbolic", "dim-label"))
    img = Gtk.Image.new_from_icon_name(icon_name)
    img.add_css_class(css)
    return img


class TuxlarpWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title=APP_TITLE)
        self.set_default_size(780, 820)
        self.cfg = load_config()
        self.game_proc: subprocess.Popen[bytes] | None = None
        self.busy_setup = False
        self._syncing_runtime_ui = False
        self._syncing_tweaks_ui = False
        self._ab_logs: list[tuple[str, pathlib.Path]] = []
        self._ab_rows: list[Gtk.Widget] = []
        self._cache_rows: list[Gtk.Widget] = []

        # Root: ToastOverlay -> ToolbarView -> HeaderBar(ViewSwitcher) + ViewStack + ViewSwitcherBar
        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        toolbar = Adw.ToolbarView()
        self.toast_overlay.set_child(toolbar)

        self.stack = Adw.ViewStack()

        header = Adw.HeaderBar()
        self.view_switcher = Adw.ViewSwitcher(
            stack=self.stack,
            policy=Adw.ViewSwitcherPolicy.WIDE,
        )
        header.set_title_widget(self.view_switcher)

        refresh_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Sistem, ayar ve önbellek durumunu yenile")
        refresh_btn.connect("clicked", lambda *_: self.refresh_all())
        header.pack_end(refresh_btn)

        toolbar.add_top_bar(header)
        toolbar.set_content(self.stack)

        bottom_bar = Adw.ViewSwitcherBar(stack=self.stack)
        toolbar.add_bottom_bar(bottom_bar)
        # Keep bottom bar hidden on normal desktop widths, shown only if window is very narrow
        bottom_bar.set_reveal(False)

        # Build all 3 native Libadwaita tabs
        self._build_launch_tab()
        self._build_settings_tab()
        self._build_bench_cache_tab()

        self.refresh_all()

    # ── TAB 1: BAŞLAT ────────────────────────────────────────────────────────
    def _build_launch_tab(self) -> None:
        page = Adw.PreferencesPage()
        sp = self.stack.add_titled_with_icon(page, "launch", "Başlat", "media-playback-start-symbolic")
        sp.set_needs_attention(False)

        launch_group = Adw.PreferencesGroup(
            title="Hızlı Başlatma — RTX 3060 12 GB (Build v8 — GPU Fast-Path)",
            description="Runtime sürümünü ve DLSS modunu seçip doğrudan başlatın. LARP_RESPECT_INI=1 ile F10 menüsü kilitsizdir; oyun içi canlı DLSS değişimi yapmayın (#3064).",
        )
        page.add(launch_group)

        self.runtime_combo = Adw.ComboRow(
            title="Runtime Sürümü",
            subtitle="Yeni Build v8 (GPU Fast-Path) ile eski yedek Build v3 arasında tek tıkla geçiş",
        )
        rt_strings = Gtk.StringList.new([f"{label}  ({hint})" for _, label, hint in RUNTIME_PROFILES])
        self.runtime_combo.set_model(rt_strings)
        rt_idx = next((i for i, (k, _, _) in enumerate(RUNTIME_PROFILES) if k == self.cfg.get("runtime_profile")), 0)
        self.runtime_combo.set_selected(rt_idx)
        self.runtime_combo.connect("notify::selected", self.on_runtime_profile_changed)
        launch_group.add(self.runtime_combo)

        self.mode_combo = Adw.ComboRow(
            title="DLSS Çözünürlük Modu",
            subtitle="Başlatmadan önce settings.ini'ye otomatik işlenir (F10 kilitsiz)",
        )
        mode_strings = Gtk.StringList.new([f"{label}  ({hint})" for _, label, hint in DLSS_MODES])
        self.mode_combo.set_model(mode_strings)
        idx = next((i for i, (k, _, _) in enumerate(DLSS_MODES) if k == self.cfg.get("mode")), 0)
        self.mode_combo.set_selected(idx)
        self.mode_combo.connect("notify::selected", self.on_mode_changed)
        launch_group.add(self.mode_combo)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_box.set_margin_top(12)
        btn_box.set_margin_bottom(4)
        btn_box.set_halign(Gtk.Align.CENTER)

        self.launch_btn = Gtk.Button(label="Oyunu Başlat")
        self.launch_btn.add_css_class("suggested-action")
        self.launch_btn.add_css_class("pill")
        self.launch_btn.set_size_request(190, 42)
        self.launch_btn.connect("clicked", self.on_launch_clicked)
        btn_box.append(self.launch_btn)

        self.setup_btn = Gtk.Button(label="Otomatik Kur / Onar")
        self.setup_btn.add_css_class("pill")
        self.setup_btn.set_tooltip_text("Resmî v1.3.0-linux-rc.1 DLL'lerini, özel Build v8 larp.exe + shader'ları ve settings.ini profilini otomatik kurar")
        self.setup_btn.connect("clicked", self.on_auto_setup_clicked)
        btn_box.append(self.setup_btn)

        self.analyze_btn = Gtk.Button(label="Son Logu Analiz Et")
        self.analyze_btn.add_css_class("pill")
        self.analyze_btn.connect("clicked", self.on_analyze_clicked)
        btn_box.append(self.analyze_btn)

        launch_group.add(btn_box)

        # Live System & Runtime Health
        health_group = Adw.PreferencesGroup(title="Sistem ve Kurulum Durumu")
        page.add(health_group)

        self.row_rebar = Adw.ActionRow(title="Resizable BAR (ReBAR / BAR1)", subtitle="Kontrol ediliyor...")
        self.row_proton = Adw.ActionRow(title="Proton (GE-Proton11-17+)", subtitle="Kontrol ediliyor...")
        self.row_dlls = Adw.ActionRow(title="DLSS / Streamline / MFG DLL'leri", subtitle="Kontrol ediliyor...")
        self.row_binary = Adw.ActionRow(title="LARP Motoru & Gölge/RT Shader'lar", subtitle="Kontrol ediliyor...")
        self.row_ini = Adw.ActionRow(title="settings.ini Profili", subtitle="Kontrol ediliyor...")

        self.health_icons: dict[Adw.ActionRow, Gtk.Widget | None] = {}
        for row in (self.row_rebar, self.row_proton, self.row_dlls, self.row_binary, self.row_ini):
            self.health_icons[row] = None
            health_group.add(row)

        # Expandable Live Output & Telemetry Log
        log_group = Adw.PreferencesGroup(title="Çıktı ve Oturum Analizi")
        page.add(log_group)

        self.log_expander = Adw.ExpanderRow(
            title="Kurulum Günlüğü / Son Oturum İstatistikleri",
            subtitle="Otomatik kurulum veya oyun çıkışı analiz çıktısı burada görünür",
        )
        self.log_expander.set_expanded(False)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_min_content_height(210)
        scrolled.set_max_content_height(340)
        scrolled.set_margin_start(8)
        scrolled.set_margin_end(8)
        scrolled.set_margin_top(6)
        scrolled.set_margin_bottom(8)

        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_monospace(True)
        self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        scrolled.set_child(self.log_view)
        self.log_expander.add_row(scrolled)
        log_group.add(self.log_expander)

    # ── TAB 2: AYARLAR ───────────────────────────────────────────────────────
    def _build_settings_tab(self) -> None:
        page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(page, "settings", "Ayarlar", "emblem-system-symbolic")

        # 0) RTX 3060 12 GB + Ryzen 5 3600 In-Game Graphics Presets & F10 Import/Export
        self.preset_group = Adw.PreferencesGroup(
            title="RTX 3060 Grafik Presetleri & Import / Export",
            description="Oyun içi 81 grafik ayarını RTX 3060 12 GB + Ryzen 5 3600'e göre tek tıkla uygular; mevcut DLSS modunuzu ve çözünürlüğünüzü korur. F10 Export/Import (.ini) formatıyla %100 uyumludur.",
        )
        page.add(self.preset_group)

        self.preset_combo = Adw.ComboRow(
            title="Oyun İçi Grafik Preseti",
            subtitle=settings_presets.BUILTIN_PRESETS[0]["subtitle"],
        )
        self.preset_combo.set_model(Gtk.StringList.new([p["title"] for p in settings_presets.BUILTIN_PRESETS]))
        saved_preset = str(self.cfg.get("graphics_preset", "rtx3060-sweetspot"))
        p_idx = next((i for i, p in enumerate(settings_presets.BUILTIN_PRESETS) if p["id"] == saved_preset), 0)
        self.preset_combo.set_selected(p_idx)
        self.preset_combo.set_subtitle(settings_presets.BUILTIN_PRESETS[p_idx]["subtitle"])
        self.preset_combo.connect("notify::selected", self.on_graphics_preset_changed)
        self.preset_group.add(self.preset_combo)

        preset_apply_row = Adw.ActionRow(
            title="Seçili Preseti Uygula",
            subtitle="İlk uygulamada mevcut ayarlarınız otomatik varsayılan yedeğe kaydedilir (bir sonraki açılışta geçerli)",
        )
        preset_btn_box = Gtk.Box(spacing=6)
        preset_btn_box.set_valign(Gtk.Align.CENTER)
        self.preset_info_btn = Gtk.Button(label="İçeriği Gör")
        self.preset_info_btn.connect("clicked", self.on_show_preset_details)
        self.preset_apply_btn = Gtk.Button(label="Preseti Uygula")
        self.preset_apply_btn.add_css_class("suggested-action")
        self.preset_apply_btn.connect("clicked", self.on_apply_graphics_preset)
        preset_btn_box.append(self.preset_info_btn)
        preset_btn_box.append(self.preset_apply_btn)
        preset_apply_row.add_suffix(preset_btn_box)
        self.preset_group.add(preset_apply_row)

        self.default_snap_row = Adw.ActionRow(
            title="Kendi Varsayılan Yedeğin (Snapshot)",
            subtitle=settings_presets.user_default_info() or "Henüz kaydedilmedi — ilk preset uygulamasında otomatik alınır",
        )
        snap_btn_box = Gtk.Box(spacing=6)
        snap_btn_box.set_valign(Gtk.Align.CENTER)
        self.save_default_btn = Gtk.Button(label="Varsayılanı Kaydet")
        self.save_default_btn.connect("clicked", self.on_save_user_default)
        self.restore_default_btn = Gtk.Button(label="Varsayılana Dön")
        self.restore_default_btn.connect("clicked", self.on_restore_user_default)
        snap_btn_box.append(self.save_default_btn)
        snap_btn_box.append(self.restore_default_btn)
        self.default_snap_row.add_suffix(snap_btn_box)
        self.preset_group.add(self.default_snap_row)

        io_row = Adw.ActionRow(
            title="Ayarları Dışa / İçe Aktar (F10 Uyumlu .ini)",
            subtitle="larp-settings-export.ini (F10 > Export/Import) veya settings.ini dosyalarını paylaşın ve yükleyin",
        )
        io_btn_box = Gtk.Box(spacing=6)
        io_btn_box.set_valign(Gtk.Align.CENTER)
        self.export_ini_btn = Gtk.Button(label="Dışa Aktar…")
        self.export_ini_btn.connect("clicked", self.on_export_settings_ini)
        self.import_ini_btn = Gtk.Button(label="İçe Aktar…")
        self.import_ini_btn.connect("clicked", self.on_import_settings_ini)
        io_btn_box.append(self.export_ini_btn)
        io_btn_box.append(self.import_ini_btn)
        io_row.add_suffix(io_btn_box)
        self.preset_group.add(io_row)

        # 1) In-App settings.ini Quick Tweaks
        self.quick_tweak_group = Adw.PreferencesGroup(
            title="Hızlı settings.ini Ayarları",
            description="~/.local/share/larp/data/7952987A/settings.ini dosyasını yorumları ve F10 uyumluluğunu koruyarak günceller (ilk değişiklikte otomatik yedeklenir; oyun çalışırken kilitlenir).",
        )
        page.add(self.quick_tweak_group)

        self.tweak_combos: dict[str, tuple[Adw.ComboRow, list[tuple[str, str]]]] = {}
        for key, title, subtitle, choices in QUICK_TWEAK_SPECS:
            combo = Adw.ComboRow(title=title, subtitle=subtitle)
            combo.set_model(Gtk.StringList.new([lbl for _, lbl in choices]))
            combo.connect("notify::selected", self.on_quick_tweak_changed, key)
            self.quick_tweak_group.add(combo)
            self.tweak_combos[key] = (combo, choices)

        ini_actions_row = Adw.ActionRow(
            title="Tam RTX 3060 Profilini Uygula / Yedekten Dön",
            subtitle="60 FPS + Reflex Boost + NIS kapalı + yerel -1.5 texture bias + görsel kayıpsız GPU tasarrufları",
        )
        ini_btn_box = Gtk.Box(spacing=6)
        ini_btn_box.set_valign(Gtk.Align.CENTER)
        self.apply_ini_btn = Gtk.Button(label="Profili Uygula")
        self.apply_ini_btn.connect("clicked", self.on_apply_ini_clicked)
        self.restore_ini_btn = Gtk.Button(label="Yedekten Geri Yükle")
        self.restore_ini_btn.connect("clicked", self.on_restore_ini_clicked)
        ini_btn_box.append(self.apply_ini_btn)
        ini_btn_box.append(self.restore_ini_btn)
        ini_actions_row.add_suffix(ini_btn_box)
        self.quick_tweak_group.add(ini_actions_row)

        # 2) RTX 3060 Hardware & Runtime Switches
        opt_group = Adw.PreferencesGroup(title="RTX 3060 12 GB & 16 GB RAM Motor Ayarları")
        page.add(opt_group)

        self.sw_mfg = Adw.SwitchRow(
            title="DLSS Frame Generation 2× (MFG Unlocker)",
            subtitle="PROTON_NVIDIA_NVCUDA=1 + Streamline 2.14.16 + Preset K (Ampere FP16)",
        )
        self.sw_mfg.set_active(bool(self.cfg.get("mfg_unlocker", True)))
        self.sw_mfg.connect("notify::active", self.on_switch_changed)
        opt_group.add(self.sw_mfg)

        self.sw_shader = Adw.SwitchRow(
            title="Ampere SM 8.6 Shader Optimizasyonu",
            subtitle="LARP_LOOP_EXIT=1 + LARP_JOIN_EDGES=1 + LARP_W32_BARRIER_OPT=1",
        )
        self.sw_shader.set_active(bool(self.cfg.get("ampere_shader_opt", True)))
        self.sw_shader.connect("notify::active", self.on_switch_changed)
        opt_group.add(self.sw_shader)

        self.sw_fast_path = Adw.SwitchRow(
            title="NVIDIA Ampere GPU Fast-Path (HOST_FLOAT + NATIVE16)",
            subtitle="Build v8'de varsayılan AÇIK — İlk açılışta varsayılan önbelleği silmeden tek seferlik ayrı ~7,5 GB hızlı yol önbelleği oluşturur (eski Build v3'te otomatik kapanır)",
        )
        self.sw_fast_path.set_active(bool(self.cfg.get("gpu_fast_path", True)) and self.selected_runtime_profile() != "rc2")
        self.sw_fast_path.set_sensitive(self.selected_runtime_profile() != "rc2")
        self.sw_fast_path.connect("notify::active", self.on_switch_changed)
        opt_group.add(self.sw_fast_path)

        self.sw_ram = Adw.SwitchRow(
            title="16 GB RAM + Ryzen 5 3600 Akıcılık Profili",
            subtitle="KEEP_DRAWN=1, EVEN_PACING=1, DStorage 4/32, Subrender 6, COPY_MEMO=1, TITLE_MEMORY=title",
        )
        self.sw_ram.set_active(bool(self.cfg.get("ram16_guard", True)))
        self.sw_ram.connect("notify::active", self.on_switch_changed)
        opt_group.add(self.sw_ram)

        self.sw_prof = Adw.SwitchRow(
            title="CPU Hazırlık Telemetrisi (LARP_PREP_PROFILE=1)",
            subtitle="play.log'a tex_send / copy_send / steps alt-kırılımını yazar",
        )
        self.sw_prof.set_active(bool(self.cfg.get("prep_profile", True)))
        self.sw_prof.connect("notify::active", self.on_switch_changed)
        opt_group.add(self.sw_prof)

        # 2b) Optional Advanced Settings (Console Profile + Resolution)
        adv_group = Adw.PreferencesGroup(
            title="Gelişmiş / Advanced (Opsiyonel)",
            description="Konsol profili (Series S / Series X) ve özel çıkış çözünürlüğü ayarları — varsayılan olarak kapalı/gizli tutulur.",
        )
        page.add(adv_group)

        self.adv_expander = Adw.ExpanderRow(
            title="Gelişmiş Konsol & Çözünürlük Ayarları",
            subtitle="Xbox Series S / Series X seçimi ve çıkış çözünürlüğü (settings.ini — bir sonraki açılışta geçerli)",
        )
        self.adv_expander.set_expanded(False)
        adv_group.add(self.adv_expander)

        self.console_combo = Adw.ComboRow(
            title="Konsol Profili (--console)",
            subtitle="RTX 3060 12 GB için Series S önerilir; Series X daha ağır iç ayar/VRAM kullanır",
        )
        self.console_combo.set_model(Gtk.StringList.new([lbl for _, lbl, _ in CONSOLE_PROFILES]))
        saved_console = str(self.cfg.get("console_profile", "series-s"))
        c_idx = next((i for i, (k, _, _) in enumerate(CONSOLE_PROFILES) if k == saved_console), 0)
        self.console_combo.set_selected(c_idx)
        self.console_combo.connect("notify::selected", self.on_console_profile_changed)
        self.adv_expander.add_row(self.console_combo)

        self.res_combo = Adw.ComboRow(
            title="Çıkış Çözünürlüğü (resolution)",
            subtitle="settings.ini içine yazılır (F10 kilidi açılmaz; sonraki başlatmada aktif olur)",
        )
        self.res_combo.set_model(Gtk.StringList.new([lbl for _, lbl in RESOLUTION_PRESETS]))
        self.res_combo.connect("notify::selected", self.on_resolution_preset_changed)
        self.adv_expander.add_row(self.res_combo)

        self.res_custom_row = Adw.EntryRow(title="Özel Çözünürlük (örn. 1600x900)")
        self.res_custom_row.set_show_apply_button(True)
        self.res_custom_row.connect("apply", self.on_custom_resolution_apply)
        self.adv_expander.add_row(self.res_custom_row)

        # 3) Paths & System Tools
        paths_group = Adw.PreferencesGroup(title="Dosya Yolları ve Sistem Araçları")
        page.add(paths_group)

        self.row_game = self._make_path_row("Oyun EXE (game_scarlett_master.exe)", self.cfg["game_exe"], self.on_pick_game_exe)
        self.row_runtime = self._make_path_row("LARP Runtime Klasörü", self.cfg["runtime_dir"], self.on_pick_runtime_dir)
        self.row_proton_path = self._make_path_row("Proton Klasörü", self.cfg["proton_dir"], self.on_pick_proton_dir)
        paths_group.add(self.row_game)
        paths_group.add(self.row_runtime)
        paths_group.add(self.row_proton_path)

        tune_row = Adw.ActionRow(
            title="16 GB RAM / zram / NVMe Çekirdek Ayarı",
            subtitle="Geçici (reboot ile sıfırlanır): swappiness=60, THP=madvise, NVMe=none (pkexec)",
        )
        tune_btn = Gtk.Button(label="Uygula")
        tune_btn.set_valign(Gtk.Align.CENTER)
        tune_btn.connect("clicked", self.on_linux_tune_clicked)
        tune_row.add_suffix(tune_btn)
        paths_group.add(tune_row)

        desk_row = Adw.ActionRow(
            title="Uygulama Menüsü Kısayolu",
            subtitle="~/.local/share/applications/tuxlarp.desktop dosyasını kurar",
        )
        desk_btn = Gtk.Button(label="Kısayol Kur")
        desk_btn.set_valign(Gtk.Align.CENTER)
        desk_btn.connect("clicked", self.on_install_desktop_clicked)
        desk_row.add_suffix(desk_btn)
        paths_group.add(desk_row)

    # ── TAB 3: ÖLÇÜM & ÖNBELLEK ──────────────────────────────────────────────
    def _build_bench_cache_tab(self) -> None:
        page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(page, "bench", "Ölçüm & Önbellek", "utilities-system-monitor-symbolic")

        # 1) A/B Benchmark Comparison
        ab_ctrl_group = Adw.PreferencesGroup(
            title="A/B Benchmark Karşılaştırma",
            description="work/ab-runs/*.log ve play.log kayıtlarından iki oturumu saf oynanış metrikleriyle (FG hariç temel FPS, p99, donmalar, CPU prep, VRAM) karşılaştırın.",
        )
        page.add(ab_ctrl_group)

        self.ab_combo_a = Adw.ComboRow(title="Baz Koşu (A)", subtitle="Referans / eski sürüm logu")
        self.ab_combo_b = Adw.ComboRow(title="Yeni Koşu (B)", subtitle="Test edilen yeni sürüm logu")
        ab_ctrl_group.add(self.ab_combo_a)
        ab_ctrl_group.add(self.ab_combo_b)

        ab_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ab_btn_box.set_margin_top(10)
        ab_btn_box.set_margin_bottom(4)
        ab_btn_box.set_halign(Gtk.Align.CENTER)

        self.ab_compare_btn = Gtk.Button(label="Karşılaştır (B − A)")
        self.ab_compare_btn.add_css_class("suggested-action")
        self.ab_compare_btn.add_css_class("pill")
        self.ab_compare_btn.connect("clicked", self.on_ab_compare_clicked)
        ab_btn_box.append(self.ab_compare_btn)

        ab_reload_btn = Gtk.Button(label="Log Listesini Yenile")
        ab_reload_btn.add_css_class("pill")
        ab_reload_btn.connect("clicked", lambda *_: self.refresh_ab_log_list())
        ab_btn_box.append(ab_reload_btn)

        ab_ctrl_group.add(ab_btn_box)

        self.ab_results_group = Adw.PreferencesGroup(
            title="Saf Oynanış Fark Tablosu",
            description="İki log seçip 'Karşılaştır' tuşuna basın.",
        )
        page.add(self.ab_results_group)

        # 2) Safe Cache Inspector (100% READ-ONLY — ZERO delete buttons!)
        self.cache_group = Adw.PreferencesGroup(
            title="Güvenli Önbellek İnceleyici (Salt-Okunur)",
            description="~/.cache/larp/ disk kullanımını yalnızca okur; hiçbir önbellek dosyasını silmez veya değiştirmez.",
        )
        page.add(self.cache_group)

        cache_hdr = Adw.ActionRow(
            title="Toplam Önbellek Boyutu (~/.cache/larp)",
            subtitle="Taranıyor...",
        )
        self.cache_summary_row = cache_hdr
        cache_btn_box = Gtk.Box(spacing=6)
        cache_btn_box.set_valign(Gtk.Align.CENTER)

        cache_rescan_btn = Gtk.Button(label="Yenile")
        cache_rescan_btn.connect("clicked", lambda *_: self.refresh_cache_inspector())
        cache_open_btn = Gtk.Button(label="Önbellek Klasörünü Aç")
        cache_open_btn.connect("clicked", self.on_open_cache_dir)
        cache_btn_box.append(cache_rescan_btn)
        cache_btn_box.append(cache_open_btn)
        cache_hdr.add_suffix(cache_btn_box)
        self.cache_group.add(cache_hdr)

    # ── Shared UI Helpers ────────────────────────────────────────────────────
    def _make_path_row(self, title: str, value: str, cb: Any) -> Adw.ActionRow:
        row = Adw.ActionRow(title=title, subtitle=value or "Seçilmedi")
        row.set_subtitle_lines(2)
        btn = Gtk.Button(label="Seç…")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", cb)
        row.add_suffix(btn)
        return row

    def _set_row_status(self, row: Adw.ActionRow, level: str, subtitle: str) -> None:
        old = self.health_icons.get(row)
        if old is not None:
            row.remove(old)
        icon = status_icon(level)
        row.add_prefix(icon)
        self.health_icons[row] = icon
        row.set_subtitle(subtitle)

    def _set_ini_editable(self, editable: bool) -> None:
        self.preset_group.set_sensitive(editable)
        self.quick_tweak_group.set_sensitive(editable)
        self.res_combo.set_sensitive(editable)
        self.res_custom_row.set_sensitive(editable)
        self.console_combo.set_sensitive(editable)

    def toast(self, msg: str) -> None:
        self.toast_overlay.add_toast(Adw.Toast.new(msg))

    def append_log(self, text: str, clear: bool = False, expand: bool = True) -> None:
        def _do() -> bool:
            buf = self.log_view.get_buffer()
            if clear:
                buf.set_text(text)
            else:
                end = buf.get_end_iter()
                buf.insert(end, text)
            if expand:
                self.log_expander.set_expanded(True)
            return False

        GLib.idle_add(_do)

    def selected_runtime_profile(self) -> str:
        idx = self.runtime_combo.get_selected()
        if 0 <= idx < len(RUNTIME_PROFILES):
            return RUNTIME_PROFILES[idx][0]
        return "v130"

    def selected_mode(self) -> str:
        idx = self.mode_combo.get_selected()
        if 0 <= idx < len(DLSS_MODES):
            return DLSS_MODES[idx][0]
        return "quality"

    def selected_console_profile(self) -> str:
        idx = self.console_combo.get_selected()
        if 0 <= idx < len(CONSOLE_PROFILES):
            return CONSOLE_PROFILES[idx][0]
        return "series-s"

    def refresh_all(self) -> None:
        self.refresh_health()
        self.sync_quick_tweaks_from_ini()
        self.refresh_ab_log_list()
        self.refresh_cache_inspector()

    # ── Settings.ini Quick Tweaks & Advanced Resolution/Console Logic ────────
    def sync_quick_tweaks_from_ini(self) -> None:
        vals, _ = read_ini_values()
        self._syncing_tweaks_ui = True
        try:
            for key, (combo, choices) in self.tweak_combos.items():
                cur = vals.get(key)
                idx = next((i for i, (v, _) in enumerate(choices) if v == cur), 0)
                combo.set_selected(idx)
            cur_res = (vals.get("resolution") or "1920x1080").strip().lower()
            res_idx = next((i for i, (v, _) in enumerate(RESOLUTION_PRESETS) if v == cur_res), None)
            if res_idx is not None:
                self.res_combo.set_selected(res_idx)
            else:
                custom_idx = next((i for i, (v, _) in enumerate(RESOLUTION_PRESETS) if v == "custom"), len(RESOLUTION_PRESETS) - 1)
                self.res_combo.set_selected(custom_idx)
            self.res_custom_row.set_text("" if cur_res == "default" else cur_res)
        finally:
            self._syncing_tweaks_ui = False

    def _apply_resolution_value(self, res_val: str) -> None:
        res_val = res_val.strip().lower()
        if res_val != "default":
            m = RESOLUTION_RE.match(res_val)
            if not m or not (640 <= int(m.group(1)) <= 7680 and 360 <= int(m.group(2)) <= 4320):
                self.toast("Geçersiz çözünürlük (örnek: 1920x1080, 1600x900, 1280x720)")
                return
        cmd = [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--set", f"resolution={res_val}", "--quiet"]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        if proc.returncode == 0:
            self.toast(f"Çözünürlük güncellendi: {res_val} (bir sonraki açılışta geçerli)")
            self.sync_quick_tweaks_from_ini()
            self.refresh_health()
        else:
            self.toast(f"Çözünürlük hatası: {proc.stderr.strip() or proc.stdout.strip()}")
            self.sync_quick_tweaks_from_ini()

    def on_console_profile_changed(self, *_args: Any) -> None:
        if self._syncing_tweaks_ui or self.game_proc is not None or self.busy_setup:
            return
        prof = self.selected_console_profile()
        self.cfg["console_profile"] = prof
        save_config(self.cfg)
        if prof == "series-x":
            self.toast("Konsol: Series X seçildi (daha yüksek VRAM/GPU yükü)")
        else:
            self.toast("Konsol: Series S seçildi (RTX 3060 12 GB önerilen)")

    def on_resolution_preset_changed(self, combo: Adw.ComboRow, _pspec: Any) -> None:
        if self._syncing_tweaks_ui or self.game_proc is not None or self.busy_setup:
            return
        idx = combo.get_selected()
        if not (0 <= idx < len(RESOLUTION_PRESETS)):
            return
        val = RESOLUTION_PRESETS[idx][0]
        if val == "custom":
            self.res_custom_row.grab_focus()
            return
        self._apply_resolution_value(val)

    def on_custom_resolution_apply(self, entry: Adw.EntryRow) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        txt = entry.get_text().strip()
        if not txt:
            return
        self._apply_resolution_value(txt)

    # ── Graphics Presets, User Default Snapshot & F10 Export/Import ──────────
    def selected_graphics_preset(self) -> dict[str, str]:
        idx = self.preset_combo.get_selected()
        if 0 <= idx < len(settings_presets.BUILTIN_PRESETS):
            return settings_presets.BUILTIN_PRESETS[idx]
        return settings_presets.BUILTIN_PRESETS[0]

    def _refresh_default_snap_subtitle(self) -> None:
        info = settings_presets.user_default_info()
        self.default_snap_row.set_subtitle(
            info or "Henüz kaydedilmedi — ilk preset uygulamasında otomatik alınır"
        )

    def on_graphics_preset_changed(self, *_args: Any) -> None:
        meta = self.selected_graphics_preset()
        self.preset_combo.set_subtitle(meta["subtitle"])
        self.cfg["graphics_preset"] = meta["id"]
        save_config(self.cfg)

    def on_show_preset_details(self, *_args: Any) -> None:
        meta = self.selected_graphics_preset()
        dlg = Adw.AlertDialog(
            heading=meta["title"],
            body=meta["summary"],
        )
        dlg.add_response("close", "Kapat")
        dlg.set_default_response("close")
        dlg.present(self)

    def on_apply_graphics_preset(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        meta = self.selected_graphics_preset()
        try:
            changes, _ = settings_presets.apply_builtin_preset(
                meta["id"],
                ini_path=SETTINGS_INI,
                preserve_mode_and_res=True,
            )
            self._refresh_default_snap_subtitle()
            self.sync_quick_tweaks_from_ini()
            self.refresh_health()
            if changes:
                self.toast(f"Preset uygulandı: {meta['title']} ({len(changes)} ayar güncellendi)")
                summary = "\n".join(f"  {k}: {old} -> {new}" for k, old, new in changes[:40])
                if len(changes) > 40:
                    summary += f"\n  ... (+{len(changes) - 40} ayar daha)"
                self.append_log(f"=== Grafik Preseti Uygulandı: {meta['title']} ===\n{summary}\n", clear=False, expand=False)
            else:
                self.toast(f"Preset zaten aktif: {meta['title']}")
        except Exception as e:
            self.toast(f"Preset hatası: {e}")

    def on_save_user_default(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        try:
            snap_path, cnt = settings_presets.save_user_default(SETTINGS_INI)
            self._refresh_default_snap_subtitle()
            self.toast(f"Varsayılan yedek kaydedildi ({cnt} ayar → {snap_path.name})")
        except Exception as e:
            self.toast(f"Yedekleme hatası: {e}")

    def on_restore_user_default(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        try:
            changes, src_name = settings_presets.restore_user_default(SETTINGS_INI)
            self.sync_quick_tweaks_from_ini()
            self.refresh_health()
            self.toast(f"Varsayılana dönüldü ({len(changes)} ayar ← {src_name})")
        except Exception as e:
            self.toast(f"Geri yükleme hatası: {e}")

    def on_export_settings_ini(self, *_args: Any) -> None:
        dlg = Gtk.FileDialog(title="Ayarları Dışa Aktar (F10 Uyumlu .ini)")
        dlg.set_initial_name("larp-settings-export.ini")
        if SETTINGS_INI.parent.is_dir():
            dlg.set_initial_folder(Gio.File.new_for_path(str(SETTINGS_INI.parent)))
        filt = Gtk.FileFilter()
        filt.set_name("INI Ayar Dosyası (*.ini)")
        filt.add_pattern("*.ini")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filt)
        dlg.set_filters(filters)

        def done(dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = dialog.save_finish(res)
                if f and f.get_path():
                    dst = pathlib.Path(f.get_path())
                    cnt = settings_presets.export_settings_file(dst, ini_path=SETTINGS_INI)
                    self.toast(f"Dışa aktarıldı: {dst.name} ({cnt} ayar — F10 Import uyumlu)")
            except GLib.Error:
                pass
            except Exception as e:
                self.toast(f"Dışa aktarma hatası: {e}")

        dlg.save(self, None, done)

    def on_import_settings_ini(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        dlg = Gtk.FileDialog(title="Ayarları İçe Aktar (larp-settings-export.ini veya settings.ini)")
        if settings_presets.PRESETS_DIR.is_dir():
            dlg.set_initial_folder(Gio.File.new_for_path(str(settings_presets.PRESETS_DIR)))
        filt = Gtk.FileFilter()
        filt.set_name("INI Ayar Dosyası (*.ini)")
        filt.add_pattern("*.ini")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filt)
        dlg.set_filters(filters)

        def done(dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = dialog.open_finish(res)
                if f and f.get_path():
                    src = pathlib.Path(f.get_path())
                    changes, skipped, fmt = settings_presets.import_settings_file(src, ini_path=SETTINGS_INI)
                    self._refresh_default_snap_subtitle()
                    self.sync_quick_tweaks_from_ini()
                    self.refresh_health()
                    extra = f", {len(skipped)} atlandı" if skipped else ""
                    self.toast(f"İçe aktarıldı ({fmt}): {len(changes)} ayar güncellendi{extra}")
            except GLib.Error:
                pass
            except Exception as e:
                self.toast(f"İçe aktarma hatası: {e}")

        dlg.open(self, None, done)

    def on_quick_tweak_changed(self, combo: Adw.ComboRow, _pspec: Any, key: str) -> None:
        if self._syncing_tweaks_ui or self.game_proc is not None or self.busy_setup:
            return
        _, choices = self.tweak_combos[key]
        idx = combo.get_selected()
        if not (0 <= idx < len(choices)):
            return
        val = choices[idx][0]
        cmd = [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--set", f"{key}={val}", "--quiet"]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        if proc.returncode == 0:
            self.toast(f"settings.ini güncellendi: {key} = {val}")
            self.refresh_health()
        else:
            self.toast(f"settings.ini hatası: {proc.stderr.strip() or proc.stdout.strip()}")
            self.sync_quick_tweaks_from_ini()

    # ── A/B Benchmark Comparison Logic ───────────────────────────────────────
    def refresh_ab_log_list(self) -> None:
        self._ab_logs = discover_ab_logs()
        if not self._ab_logs:
            empty = Gtk.StringList.new(["Log bulunamadı"])
            self.ab_combo_a.set_model(empty)
            self.ab_combo_b.set_model(Gtk.StringList.new(["Log bulunamadı"]))
            self.ab_compare_btn.set_sensitive(False)
            return
        labels = [lbl for lbl, _ in self._ab_logs]
        self.ab_combo_a.set_model(Gtk.StringList.new(labels))
        self.ab_combo_b.set_model(Gtk.StringList.new(labels))
        self.ab_compare_btn.set_sensitive(len(self._ab_logs) >= 2)

        # Smart defaults: B = newest v130 or play.log (index 0); A = newest v3/rc2/baseline
        idx_b = 0
        idx_a = next(
            (i for i, (lbl, _) in enumerate(self._ab_logs) if i != idx_b and any(k in lbl for k in ("v3", "baseline", "custom-rc2"))),
            min(1, len(self._ab_logs) - 1),
        )
        self.ab_combo_a.set_selected(idx_a)
        self.ab_combo_b.set_selected(idx_b)

    def _clear_ab_rows(self) -> None:
        for w in self._ab_rows:
            self.ab_results_group.remove(w)
        self._ab_rows.clear()

    def on_ab_compare_clicked(self, *_args: Any) -> None:
        if len(self._ab_logs) < 2:
            self.toast("Karşılaştırma için en az 2 log dosyası gerekli")
            return
        ia = self.ab_combo_a.get_selected()
        ib = self.ab_combo_b.get_selected()
        if not (0 <= ia < len(self._ab_logs) and 0 <= ib < len(self._ab_logs)):
            return
        label_a, path_a = self._ab_logs[ia]
        label_b, path_b = self._ab_logs[ib]
        self.ab_compare_btn.set_sensitive(False)
        self.ab_results_group.set_description("Analiz ediliyor…")

        def worker() -> None:
            cmd = [sys.executable, "-B", str(SCRIPT_DIR / "analyze-run.py"), "--json", str(path_a), str(path_b)]
            proc = subprocess.run(cmd, text=True, capture_output=True)

            def render() -> bool:
                self.ab_compare_btn.set_sensitive(True)
                self._clear_ab_rows()
                if proc.returncode != 0:
                    self.ab_results_group.set_description(f"Analiz hatası: {(proc.stderr or proc.stdout).strip()}")
                    return False
                try:
                    data = json.loads(proc.stdout)
                    a, b = data[0], data[1]
                except Exception as e:
                    self.ab_results_group.set_description(f"JSON ayrıştırma hatası: {e}")
                    return False

                use_pure = a.get("pure_windows", 0) > 0 and b.get("pure_windows", 0) > 0
                mode_lbl = "Saf oynanış (>=4000 draw, FG-geçişsiz)" if use_pure else "Tüm oynanış (>=1000 draw)"
                self.ab_results_group.set_description(f"{mode_lbl}\nA: {label_a}\nB: {label_b}")

                if a.get("gameplay_windows", 0) == 0 or b.get("gameplay_windows", 0) == 0:
                    r = Adw.ActionRow(title="Yetersiz telemetri", subtitle="Seçilen loglardan birinde oynanış penceresi bulunamadı.")
                    self.ab_results_group.add(r)
                    self._ab_rows.append(r)
                    return False

                def pct(num: int, den: int) -> float:
                    return (100.0 * num / den) if den > 0 else 0.0

                if use_pure:
                    wa, wb = a["pure_windows"], b["pure_windows"]
                    metrics = [
                        ("Oynanış Penceresi", float(wa), float(wb), ".0f", " pencere", None),
                        ("Temel FPS (FG hariç)", a["pure_fps_med"], b["pure_fps_med"], ".1f", " fps", True),
                        ("p99 Kare Süresi", a["pure_p99_med_ms"], b["pure_p99_med_ms"], ".1f", " ms", False),
                        ("En Uzun Kare (Max)", a["pure_longest_ms"], b["pure_longest_ms"], ".1f", " ms", False),
                        (">100 ms Pencere Oranı", pct(a["pure_over_100ms"], wa), pct(b["pure_over_100ms"], wb), ".1f", "%", False),
                        (">250 ms Pencere Oranı", pct(a["pure_over_250ms"], wa), pct(b["pure_over_250ms"], wb), ".1f", "%", False),
                        ("CPU preparing (Ortanca)", a["pure_prep_med_ms"], b["pure_prep_med_ms"], ".1f", " ms", False),
                        ("GPU Busy (Ortanca)", a["pure_busy_med"], b["pure_busy_med"], ".0f", "%", None),
                        ("Tepe VRAM", float(a["vram_peak_mb"]), float(b["vram_peak_mb"]), ".0f", " MB", False),
                        ("Tepe Process RSS", float(a["rss_peak_mb"]), float(b["rss_peak_mb"]), ".0f", " MB", False),
                    ]
                else:
                    wa, wb = a["gameplay_windows"], b["gameplay_windows"]
                    metrics = [
                        ("Oynanış Penceresi", float(wa), float(wb), ".0f", " pencere", None),
                        ("Temel FPS (FG hariç)", a["fps_med"], b["fps_med"], ".1f", " fps", True),
                        ("p99 Kare Süresi", a["p99_med_ms"], b["p99_med_ms"], ".1f", " ms", False),
                        ("En Uzun Kare (Max)", a["longest_ms"], b["longest_ms"], ".1f", " ms", False),
                        (">100 ms Pencere Oranı", pct(a["win_over_100ms"], wa), pct(b["win_over_100ms"], wb), ".1f", "%", False),
                        (">250 ms Pencere Oranı", pct(a["win_over_250ms"], wa), pct(b["win_over_250ms"], wb), ".1f", "%", False),
                        ("CPU preparing (Ortanca)", a["prep_med_ms"], b["prep_med_ms"], ".1f", " ms", False),
                        ("GPU Busy (Ortanca)", a["busy_med"], b["busy_med"], ".0f", "%", None),
                        ("Tepe VRAM", float(a["vram_peak_mb"]), float(b["vram_peak_mb"]), ".0f", " MB", False),
                        ("Tepe Process RSS", float(a["rss_peak_mb"]), float(b["rss_peak_mb"]), ".0f", " MB", False),
                    ]

                for title, va, vb, fmt, unit, higher_is_better in metrics:
                    diff = vb - va
                    sign = "+" if diff > 0 else ""
                    row = Adw.ActionRow(
                        title=title,
                        subtitle=f"A: {format(va, fmt)}{unit}   →   B: {format(vb, fmt)}{unit}",
                    )
                    delta_lbl = Gtk.Label(label=f"{sign}{format(diff, fmt)}{unit}")
                    delta_lbl.set_valign(Gtk.Align.CENTER)
                    delta_lbl.add_css_class("monospace")
                    if higher_is_better is not None and abs(diff) >= 0.05:
                        improved = (diff > 0) if higher_is_better else (diff < 0)
                        delta_lbl.add_css_class("success" if improved else "error")
                    else:
                        delta_lbl.add_css_class("dim-label")
                    row.add_suffix(delta_lbl)
                    self.ab_results_group.add(row)
                    self._ab_rows.append(row)
                return False

            GLib.idle_add(render)

        threading.Thread(target=worker, daemon=True).start()

    # ── Safe Cache Inspector (100% READ-ONLY) ────────────────────────────────
    def _clear_cache_rows(self) -> None:
        for w in self._cache_rows:
            self.cache_group.remove(w)
        self._cache_rows.clear()

    def refresh_cache_inspector(self) -> None:
        self.cache_summary_row.set_subtitle("Taranıyor (salt-okunur)…")

        def worker() -> None:
            if not LARP_CACHE_DIR.is_dir():
                def missing() -> bool:
                    self._clear_cache_rows()
                    self.cache_summary_row.set_subtitle("~/.cache/larp henüz oluşturulmamış")
                    return False

                GLib.idle_add(missing)
                return

            top_items: list[tuple[str, int, int, str]] = []
            blob_items: list[tuple[str, int, int]] = []
            grand_total = 0

            for name, desc in (
                ("pipelines", "Pipeline önbelleği (blobs-* + manifest + created-shaders.bin)"),
                ("gl-shader-cache", "NVIDIA OpenGL/Vulkan sürücü shader önbelleği"),
                ("shaders", "Çevrilmiş DXIL shader önbelleği (v1.3.0 kapsamlı anahtar)"),
                ("dstorage", "DirectStorage akış önbelleği"),
                ("images", "Önbellek görselleri"),
            ):
                p = LARP_CACHE_DIR / name
                if p.exists():
                    sz, cnt = dir_size_bytes(p)
                    grand_total += sz
                    top_items.append((name, sz, cnt, desc))

            # Include any other top-level dirs/files safely
            known = {"pipelines", "gl-shader-cache", "shaders", "dstorage", "images"}
            try:
                for entry in sorted(LARP_CACHE_DIR.iterdir(), key=lambda x: x.name):
                    if entry.name in known:
                        continue
                    if entry.is_dir():
                        sz, cnt = dir_size_bytes(entry)
                    else:
                        sz, cnt = entry.stat().st_size, 1
                    grand_total += sz
                    top_items.append((entry.name, sz, cnt, "Ek önbellek dizini"))
            except OSError:
                pass

            pipe_dir = LARP_CACHE_DIR / "pipelines"
            if pipe_dir.is_dir():
                try:
                    for sub in sorted(pipe_dir.iterdir(), key=lambda x: x.name):
                        if sub.is_dir() and sub.name.startswith("blobs-"):
                            sz, cnt = dir_size_bytes(sub)
                            blob_items.append((sub.name, sz, cnt))
                except OSError:
                    pass
            blob_items.sort(key=lambda x: x[1], reverse=True)

            def render() -> bool:
                self._clear_cache_rows()
                self.cache_summary_row.set_subtitle(f"Toplam: {fmt_bytes(grand_total)} — salt-okunur tarama tamamlandı")
                for name, sz, cnt, desc in sorted(top_items, key=lambda x: x[1], reverse=True):
                    row = Adw.ActionRow(title=f"{name}/", subtitle=f"{desc} ({cnt} dosya)")
                    lbl = Gtk.Label(label=fmt_bytes(sz))
                    lbl.set_valign(Gtk.Align.CENTER)
                    lbl.add_css_class("monospace")
                    row.add_suffix(lbl)
                    self.cache_group.add(row)
                    self._cache_rows.append(row)

                if blob_items:
                    exp = Adw.ExpanderRow(
                        title=f"pipelines/blobs-* Kırılımı ({len(blob_items)} küme)",
                        subtitle="Her Proton / shader-key kümesi ayrı blobs-* klasöründe izole tutulur (salt-okunur)",
                    )
                    for bname, bsz, bcnt in blob_items:
                        sub_row = Adw.ActionRow(title=bname, subtitle=f"{bcnt} dosya")
                        blbl = Gtk.Label(label=fmt_bytes(bsz))
                        blbl.set_valign(Gtk.Align.CENTER)
                        blbl.add_css_class("monospace")
                        sub_row.add_suffix(blbl)
                        exp.add_row(sub_row)
                    self.cache_group.add(exp)
                    self._cache_rows.append(exp)
                return False

            GLib.idle_add(render)

        threading.Thread(target=worker, daemon=True).start()

    def on_open_cache_dir(self, *_args: Any) -> None:
        LARP_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", str(LARP_CACHE_DIR)])
        except Exception as e:
            self.toast(f"Klasör açılamadı: {e}")

    # ── Runtime / Mode / Switch / Picker Handlers ────────────────────────────
    def _sync_fast_path_for_runtime(self) -> None:
        is_rc2 = self.selected_runtime_profile() == "rc2"
        self._syncing_runtime_ui = True
        try:
            self.sw_fast_path.set_sensitive(not is_rc2)
            self.sw_fast_path.set_active(False if is_rc2 else bool(self.cfg.get("gpu_fast_path", True)))
        finally:
            self._syncing_runtime_ui = False

    def on_runtime_profile_changed(self, *_args: Any) -> None:
        if self._syncing_runtime_ui:
            return
        prof = self.selected_runtime_profile()
        self.cfg["runtime_profile"] = prof
        if prof in ("v130", "rc2"):
            self.cfg["runtime_dir"] = runtime_dir_for_profile(prof, self.cfg.get("runtime_dir", ""))
            self.row_runtime.set_subtitle(self.cfg["runtime_dir"])
        save_config(self.cfg)
        self._sync_fast_path_for_runtime()
        self.refresh_health()

    def on_mode_changed(self, *_args: Any) -> None:
        self.cfg["mode"] = self.selected_mode()
        save_config(self.cfg)

    def on_switch_changed(self, *_args: Any) -> None:
        if self._syncing_runtime_ui:
            return
        self.cfg["mfg_unlocker"] = self.sw_mfg.get_active()
        self.cfg["ampere_shader_opt"] = self.sw_shader.get_active()
        if self.selected_runtime_profile() != "rc2":
            self.cfg["gpu_fast_path"] = self.sw_fast_path.get_active()
        self.cfg["ram16_guard"] = self.sw_ram.get_active()
        self.cfg["prep_profile"] = self.sw_prof.get_active()
        save_config(self.cfg)

    def on_pick_game_exe(self, *_args: Any) -> None:
        dlg = Gtk.FileDialog(title="game_scarlett_master.exe Seç")
        filt = Gtk.FileFilter()
        filt.set_name("Windows Çalıştırılabilir (*.exe)")
        filt.add_pattern("*.exe")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filt)
        dlg.set_filters(filters)

        def done(dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = dialog.open_finish(res)
                if f and f.get_path():
                    self.cfg["game_exe"] = f.get_path()
                    save_config(self.cfg)
                    self.row_game.set_subtitle(self.cfg["game_exe"])
                    self.refresh_health()
            except GLib.Error:
                pass

        dlg.open(self, None, done)

    def on_pick_runtime_dir(self, *_args: Any) -> None:
        dlg = Gtk.FileDialog(title="LARP Runtime Klasörü Seç")

        def done(dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = dialog.select_folder_finish(res)
                if f and f.get_path():
                    chosen = f.get_path()
                    prof = infer_runtime_profile(chosen)
                    self.cfg["runtime_dir"] = chosen
                    self.cfg["runtime_profile"] = prof
                    save_config(self.cfg)
                    self.row_runtime.set_subtitle(chosen)
                    self._syncing_runtime_ui = True
                    try:
                        idx = next((i for i, (k, _, _) in enumerate(RUNTIME_PROFILES) if k == prof), 2)
                        self.runtime_combo.set_selected(idx)
                    finally:
                        self._syncing_runtime_ui = False
                    self._sync_fast_path_for_runtime()
                    self.refresh_health()
            except GLib.Error:
                pass

        dlg.select_folder(self, None, done)

    def on_pick_proton_dir(self, *_args: Any) -> None:
        dlg = Gtk.FileDialog(title="GE-Proton11-17+ Klasörü Seç")

        def done(dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                f = dialog.select_folder_finish(res)
                if f and f.get_path():
                    self.cfg["proton_dir"] = f.get_path()
                    save_config(self.cfg)
                    self.row_proton_path.set_subtitle(self.cfg["proton_dir"])
                    self.refresh_health()
            except GLib.Error:
                pass

        dlg.select_folder(self, None, done)

    def refresh_health(self) -> None:
        rt = pathlib.Path(self.cfg["runtime_dir"])
        proton = pathlib.Path(self.cfg["proton_dir"])

        # 1) ReBAR
        bar1 = check_rebar_mib()
        if bar1 is None:
            self._set_row_status(self.row_rebar, "warn", "nvidia-smi okunamadı")
        elif bar1 >= 4096:
            self._set_row_status(self.row_rebar, "ok", f"Aktif — BAR1: {bar1} MiB (GPU_UPLOAD hazır)")
        else:
            self._set_row_status(
                self.row_rebar,
                "warn",
                f"Kapalı — BAR1: {bar1} MiB (BIOS'ta Above 4G Decoding + Re-Size BAR açın)",
            )

        # 2) Proton
        if proton.is_dir() and (proton / "proton").is_file():
            if "11-14" in proton.name:
                self._set_row_status(self.row_proton, "warn", f"{proton.name} (Xid 109 riski — GE-Proton11-17 önerilir)")
            else:
                self._set_row_status(self.row_proton, "ok", f"Hazır — {proton.name}")
        else:
            self._set_row_status(self.row_proton, "err", f"Bulunamadı: {proton}")

        # 3) DLSS / Streamline / MFG DLLs
        has_dlss = (rt / "bin/dlss/nvngx_dlss.dll").is_file() or (LARP_DATA_DIR / "dlss/nvngx_dlss.dll").is_file()
        has_sl = (rt / "bin/streamline/sl.interposer.dll").is_file()
        has_mfg = (rt / "bin/mfg/winmm.dll").is_file()
        parts = [
            f"DLSS {'✓' if has_dlss else '✗'}",
            f"Streamline {'✓' if has_sl else '✗'}",
            f"MFG {'✓' if has_mfg else '✗'}",
        ]
        if has_dlss and has_sl and has_mfg:
            self._set_row_status(self.row_dlls, "ok", " • ".join(parts))
        elif has_dlss:
            self._set_row_status(self.row_dlls, "warn", " • ".join(parts) + " ('Otomatik Kur' ile tamamlayın)")
        else:
            self._set_row_status(self.row_dlls, "err", " • ".join(parts) + " ('Otomatik Kur' ile kurun)")

        # 4) Binary & shaders
        exe = rt / "bin/larp.exe"
        shadow_dxil = rt / "bin/shader-replace/191ecaed66eea3b1.compute.dxil"
        run_sh = rt / "linux/run.sh"
        if exe.is_file() and shadow_dxil.is_file() and run_sh.is_file():
            mb = exe.stat().st_size / (1024 * 1024)
            prof_tag = "v1.3.0 Build v8" if self.selected_runtime_profile() == "v130" else (
                "v1.2.6-rc.2 Build v3 Yedek" if self.selected_runtime_profile() == "rc2" else rt.name
            )
            self._set_row_status(self.row_binary, "ok", f"Hazır ({prof_tag}) — larp.exe ({mb:.1f} MiB) + shader-replace + linux/run.sh")
        else:
            self._set_row_status(self.row_binary, "err", "Eksik — 'Otomatik Kur' ile v1.3.0-rc.1 runtime + Build v8 yerleştirin")

        # 5) settings.ini
        vals, has_bak = read_ini_values()
        cur_mode = vals.get("upscaler_mode")
        if cur_mode:
            fg = vals.get("frame_generation", "?")
            rfx = vals.get("reflex", "?")
            bak_txt = "yedek mevcut" if has_bak else "henüz yedeklenmedi"
            self._set_row_status(self.row_ini, "ok", f"mode={cur_mode} • FG={fg} • Reflex={rfx} ({bak_txt})")
        else:
            self._set_row_status(self.row_ini, "warn", "settings.ini henüz yok ('Profili Uygula' ile oluşturulur)")

    def on_apply_ini_clicked(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        mode = self.selected_mode()
        cmd = [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        out = (proc.stdout or "") + (proc.stderr or "")
        self.append_log(f"$ {' '.join(cmd)}\n{out}\n", clear=True)
        self.refresh_health()
        self.sync_quick_tweaks_from_ini()
        if proc.returncode == 0:
            self.toast(f"settings.ini ({mode}) profili uygulandı")
        else:
            self.toast("settings.ini uygulanırken hata oluştu")

    def on_restore_ini_clicked(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        cmd = [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", "restore"]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        out = (proc.stdout or "") + (proc.stderr or "")
        self.append_log(f"$ {' '.join(cmd)}\n{out}\n", clear=True)
        self.refresh_health()
        self.sync_quick_tweaks_from_ini()
        if proc.returncode == 0:
            self.toast("Orijinal settings.ini yedekten geri yüklendi")
        else:
            self.toast("Yedek bulunamadı veya geri yükleme başarısız")

    def on_linux_tune_clicked(self, *_args: Any) -> None:
        script = SCRIPT_DIR / "linux-16gb-tune.sh"
        if not script.is_file():
            self.toast("linux-16gb-tune.sh bulunamadı")
            return

        def worker() -> None:
            self.append_log("16 GB RAM / zram / NVMe çekirdek ayarı uygulanıyor (pkexec)...\n", clear=True)
            proc = subprocess.run(["pkexec", "bash", str(script)], text=True, capture_output=True)
            self.append_log((proc.stdout or "") + (proc.stderr or "") + "\n")
            msg = "16 GB RAM çekirdek ayarı uygulandı" if proc.returncode == 0 else "İptal edildi veya yetki hatası"
            GLib.idle_add(self.toast, msg)

        threading.Thread(target=worker, daemon=True).start()

    def on_install_desktop_clicked(self, *_args: Any) -> None:
        script = SCRIPT_DIR / "install-desktop.sh"
        proc = subprocess.run(["bash", str(script)], text=True, capture_output=True)
        self.append_log((proc.stdout or "") + (proc.stderr or "") + "\n", clear=True)
        if proc.returncode == 0:
            self.toast("Tuxlarp uygulama menüsüne eklendi")
        else:
            self.toast("Kısayol kurulumu başarısız")

    def on_analyze_clicked(self, *_args: Any) -> None:
        if not PLAY_LOG.is_file():
            self.toast("~/.local/share/larp/play.log bulunamadı")
            return
        cmd = [sys.executable, "-B", str(SCRIPT_DIR / "analyze-run.py"), str(PLAY_LOG)]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        self.append_log((proc.stdout or "") + (proc.stderr or ""), clear=True, expand=True)
        self.toast("Son oturum analizi güncellendi")

    def on_auto_setup_clicked(self, *_args: Any) -> None:
        if self.busy_setup or self.game_proc is not None:
            return
        if self.selected_runtime_profile() == "rc2":
            self.toast("Eski Build v3 yedeği korunur; Otomatik Kur için 'v1.3.0-rc.1 — Build v8' seçin")
            return
        self.busy_setup = True
        self.setup_btn.set_sensitive(False)
        self.launch_btn.set_sensitive(False)
        self._set_ini_editable(False)
        mode = self.selected_mode()
        rt = pathlib.Path(self.cfg["runtime_dir"])
        proton = pathlib.Path(self.cfg["proton_dir"])

        def finish(ok: bool, msg: str) -> bool:
            self.busy_setup = False
            self.setup_btn.set_sensitive(True)
            self.launch_btn.set_sensitive(self.game_proc is None)
            self._set_ini_editable(self.game_proc is None)
            self.refresh_health()
            self.sync_quick_tweaks_from_ini()
            self.toast(msg)
            return False

        def worker() -> None:
            try:
                self.append_log(f"=== Tuxlarp Otomatik Kurulum (v1.3.0-linux-rc.1 / Build v8) ===\nHedef runtime: {rt}\n\n", clear=True)
                rt.mkdir(parents=True, exist_ok=True)

                need_full_pack = not (
                    (rt / "bin/dlss/nvngx_dlss.dll").is_file()
                    and (rt / "bin/streamline/sl.interposer.dll").is_file()
                    and (rt / "bin/mfg/winmm.dll").is_file()
                    and (rt / "linux/run.sh").is_file()
                )

                if need_full_pack:
                    self.append_log("1/4) Resmî LARP v1.3.0-linux-rc.1 FULL paketi (DLSS/Streamline/MFG/FSR) indiriliyor...\n")
                    with tempfile.TemporaryDirectory(prefix="tuxlarp-") as td:
                        tmp = pathlib.Path(td)
                        zip_path = tmp / V130_FULL_ZIP
                        expected_sha = V130_FULL_ZIP_SHA256
                        try:
                            sha_path = tmp / V130_SHA256_TXT
                            urllib.request.urlretrieve(f"{V130_RELEASE_BASE}/{V130_SHA256_TXT}", sha_path)
                            for line in sha_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                                if V130_FULL_ZIP in line:
                                    expected_sha = line.strip().split()[0].lower()
                                    break
                        except Exception:
                            pass
                        self.append_log(f"    İndiriliyor: {V130_FULL_ZIP} (~127 MiB)...\n")
                        urllib.request.urlretrieve(f"{V130_RELEASE_BASE}/{V130_FULL_ZIP}", zip_path)
                        h = hashlib.sha256()
                        with zip_path.open("rb") as f:
                            for chunk in iter(lambda: f.read(1 << 20), b""):
                                h.update(chunk)
                        got_sha = h.hexdigest().lower()
                        if expected_sha and got_sha != expected_sha:
                            raise RuntimeError(f"SHA-256 uyuşmazlığı! Beklenen {expected_sha}, gelen {got_sha}")
                        self.append_log(f"    SHA-256 doğrulandı: {got_sha[:16]}…\n    Açılıyor…\n")
                        with zipfile.ZipFile(zip_path) as zf:
                            names = zf.namelist()
                            top_dirs = {n.split("/", 1)[0] for n in names if "/" in n}
                            strip_prefix = ""
                            if len(top_dirs) == 1:
                                only = next(iter(top_dirs))
                                if f"{only}/bin/larp.exe" in names or f"{only}/linux/run.sh" in names:
                                    strip_prefix = only + "/"
                            for info in zf.infolist():
                                rel = info.filename[len(strip_prefix):] if strip_prefix and info.filename.startswith(strip_prefix) else info.filename
                                if not rel or rel.endswith("/"):
                                    continue
                                dest = rt / rel
                                dest.parent.mkdir(parents=True, exist_ok=True)
                                tmp_dest = dest.with_name(dest.name + ".new")
                                with zf.open(info) as src, tmp_dest.open("wb") as dst:
                                    shutil.copyfileobj(src, dst)
                                os.replace(tmp_dest, dest)
                        for sh in (rt / "linux").glob("*.sh"):
                            sh.chmod(sh.stat().st_mode | 0o111)
                    self.append_log("    Resmî v1.3.0-linux-rc.1 runtime & DLL'ler yerleştirildi.\n")
                else:
                    self.append_log("1/4) Resmî DLL'ler (DLSS/Streamline/MFG) zaten mevcut — atlandı.\n")

                # Step 2: Link/copy DLSS DLLs into ~/.local/share/larp/dlss too
                dlss_src = rt / "bin/dlss"
                dlss_dst = LARP_DATA_DIR / "dlss"
                if dlss_src.is_dir():
                    dlss_dst.mkdir(parents=True, exist_ok=True)
                    linked = 0
                    for dll in ("nvngx_dlss.dll", "nvngx_dlssg.dll", "nvngx_dlssd.dll"):
                        s = dlss_src / dll
                        d = dlss_dst / dll
                        if s.is_file() and not d.exists():
                            shutil.copy2(s, d)
                            linked += 1
                    self.append_log(f"2/4) ~/.local/share/larp/dlss kontrol edildi ({linked} yeni DLL kopyalandı).\n")

                # Step 3: Atomically overlay locally compiled Build v6 larp.exe + updated DXILs + fixed linux/run.sh
                built_exe = REPO_ROOT / "target/x86_64-pc-windows-msvc/release/larp.exe"
                built_shaders = REPO_ROOT / "target/shader-replace"
                repo_run_sh = REPO_ROOT / "linux/run.sh"
                if repo_run_sh.is_file() and (rt / "linux").is_dir():
                    atomic_copy(repo_run_sh, rt / "linux/run.sh")
                    (rt / "linux/run.sh").chmod((rt / "linux/run.sh").stat().st_mode | 0o111)
                if built_exe.is_file():
                    atomic_copy(built_exe, rt / "bin/larp.exe")
                    copied_dxil = 0
                    if built_shaders.is_dir():
                        for h in CUSTOM_DXIL_HASHES:
                            for sub in ("", "heap-2097152", "nvidia-od", "nvidia-od/heap-2097152"):
                                src = built_shaders / sub / f"{h}.compute.dxil"
                                if src.is_file():
                                    dst = rt / "bin/shader-replace" / sub / f"{h}.compute.dxil"
                                    atomic_copy(src, dst)
                                    copied_dxil += 1
                    self.append_log(f"3/4) Özel Build v8 larp.exe, {copied_dxil} güncellenmiş gölge/RT DXIL ve F10-uyumlu linux/run.sh atomik olarak yerleştirildi.\n")
                else:
                    self.append_log("3/4) Yerel derlenmiş target/.../larp.exe bulunamadı (mevcut bin/larp.exe korundu; derlemek için 'bash linux/build.sh').\n")

                # Step 3b: Initialize prefix / d3dcompiler_47 if prefix doesn't exist yet
                prefix_reg = LARP_DATA_DIR / "prefix/pfx/system.reg"
                setup_sh = rt / "linux/setup.sh"
                if not prefix_reg.is_file() and setup_sh.is_file() and proton.is_dir():
                    self.append_log("    İlk Proton prefix & d3dcompiler_47 kurulumu çalıştırılıyor (linux/setup.sh)...\n")
                    env = os.environ.copy()
                    env["PROTONPATH"] = str(proton)
                    env["LARP_LINUX_DLSS_DIR"] = str(rt / "bin/dlss")
                    p = subprocess.run(["bash", str(setup_sh), "--gpu", "nvidia"], cwd=str(rt / "linux"), env=env, text=True, capture_output=True)
                    self.append_log((p.stdout or "") + (p.stderr or ""))

                # Step 4: Apply verified RTX 3060 settings.ini profile
                self.append_log(f"4/4) settings.ini ({mode}) profili uygulanıyor (ilk çalıştırmada otomatik yedeklenir)...\n")
                p = subprocess.run(
                    [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode],
                    text=True,
                    capture_output=True,
                )
                self.append_log((p.stdout or "") + (p.stderr or "") + "\n")
                if p.returncode != 0:
                    raise RuntimeError("settings.ini profili uygulanamadı")

                self.append_log("✓ Kurulum tamamlandı! Artık 'Oyunu Başlat' ile girebilirsiniz.\n")
                GLib.idle_add(finish, True, "Otomatik kurulum tamamlandı!")
            except Exception as e:
                self.append_log(f"\nHATA: {e}\n")
                GLib.idle_add(finish, False, f"Kurulum hatası: {e}")

        threading.Thread(target=worker, daemon=True).start()

    def build_launch_env(self, rt: pathlib.Path, proton: pathlib.Path) -> dict[str, str]:
        env = os.environ.copy()
        env.update(parse_env_file(SCRIPT_DIR / "profile-rtx3060-16gb.env"))

        # Keep settings.ini & F10 unlocked in linux/run.sh
        env["LARP_RESPECT_INI"] = "1"
        env["PROTONPATH"] = str(proton)
        if (rt / "bin/dlss").is_dir():
            env["LARP_LINUX_DLSS_DIR"] = str(rt / "bin/dlss")

        if self.sw_mfg.get_active():
            env["LARP_MFG_UNLOCKER"] = "1"
            env["PROTON_NVIDIA_NVCUDA"] = "1"
        else:
            env["LARP_MFG_UNLOCKER"] = "0"

        if self.sw_shader.get_active():
            env["LARP_LOOP_EXIT"] = "1"
            env["LARP_JOIN_EDGES"] = "1"
            env["LARP_W32_BARRIER_OPT"] = "1"
        else:
            env["LARP_LOOP_EXIT"] = "0"
            env["LARP_JOIN_EDGES"] = "0"
            env["LARP_W32_BARRIER_OPT"] = "0"

        use_fast_path = self.sw_fast_path.get_active() and self.selected_runtime_profile() != "rc2"
        if use_fast_path:
            env["LARP_HOST_FLOAT"] = "1"
            env["LARP_SHADER_NATIVE16"] = "1"
        else:
            env["LARP_HOST_FLOAT"] = "0"
            env["LARP_SHADER_NATIVE16"] = "0"

        if self.sw_ram.get_active():
            env["LARP_KEEP_DRAWN_PIPELINES"] = "1"
            env["LARP_EVEN_PACING"] = "1"
            env["LARP_DSTORAGE_WORKERS"] = "4"
            env["LARP_DSTORAGE_STAGING_MB"] = "32"
            env["LARP_HOST_RAM_FLOOR_MB"] = "1536"
            env["LARP_TITLE_MEMORY"] = "title"
            env["LARP_SUBRENDER_WORKERS"] = "6"
            env["LARP_DESCRIPTOR_STRIPES"] = "1"
            env["LARP_COPY_MEMO"] = "1"
            env["LARP_TEXTURE_AT_CACHE"] = "1"
        else:
            for k in ("LARP_EVEN_PACING", "LARP_COPY_MEMO", "LARP_TEXTURE_AT_CACHE", "LARP_DESCRIPTOR_STRIPES"):
                env.pop(k, None)

        env["LARP_PREP_PROFILE"] = "1" if self.sw_prof.get_active() else "0"

        for bad in (
            "LARP_PIPELINE_WAIT_MS",
            "LARP_XMA_PRIORITY",
            "LARP_CARD_TIMES",
            "LARP_UPSCALER",
            "LARP_UPSCALER_SCALE",
            "LARP_SHARPENING",
            "LARP_FRAME_RATE",
            "LARP_REFLEX",
            "LARP_FRAME_GENERATION",
            "LARP_FRAME_GENERATOR",
        ):
            env.pop(bad, None)

        return env

    def on_launch_clicked(self, *_args: Any) -> None:
        if self.game_proc is not None or self.busy_setup:
            return
        game_exe = pathlib.Path(self.cfg["game_exe"])
        rt = pathlib.Path(self.cfg["runtime_dir"])
        proton = pathlib.Path(self.cfg["proton_dir"])
        mode = self.selected_mode()

        if not game_exe.is_file():
            self.toast("Önce Ayarlar sekmesinden game_scarlett_master.exe seçin")
            return
        if not (rt / "linux/run.sh").is_file() or not (rt / "bin/larp.exe").is_file():
            self.toast("Runtime eksik — önce 'Otomatik Kur / Onar' çalıştırın")
            return
        if not (proton / "proton").is_file():
            self.toast("Geçerli bir GE-Proton11-17+ klasörü seçin")
            return

        if SETTINGS_INI.is_file():
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--set-mode", mode, "--quiet"],
                check=False,
            )
        else:
            subprocess.run(
                [sys.executable, "-B", str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode],
                check=False,
            )

        env = self.build_launch_env(rt, proton)
        console_profile = self.selected_console_profile()
        ini_vals, _ = read_ini_values()
        cur_res = ini_vals.get("resolution", "1920x1080")
        cmd = ["bash", "./run.sh", "--gpu", "nvidia", str(game_exe), "--", "--console", console_profile]
        fast_path_on = env.get("LARP_HOST_FLOAT") == "1" and env.get("LARP_SHADER_NATIVE16") == "1"
        fast_path_txt = "AÇIK (HOST_FLOAT=1, NATIVE16=1)" if fast_path_on else "Kapalı"

        self.launch_btn.set_sensitive(False)
        self.launch_btn.set_label("Oyun Çalışıyor…")
        self.setup_btn.set_sensitive(False)
        self._set_ini_editable(False)
        self.append_log(
            f"=== Başlatılıyor: DLSS {mode.upper()} ({console_profile.upper()}, {cur_res}) ===\n"
            f"Runtime   : {rt}\n"
            f"Konsol    : --console {console_profile}\n"
            f"Çözünürlük: {cur_res}\n"
            f"Proton    : {proton.name}\n"
            f"Preset    : {env.get('LARP_DLSS_PRESET', 'K')}\n"
            f"Fast-Path : {fast_path_txt}\n"
            f"F10 Kilit : Serbest (LARP_RESPECT_INI=1)\n\n",
            clear=True,
            expand=True,
        )
        self.toast(f"GTA VI ({mode.capitalize()}) başlatıldı")

        def waiter() -> None:
            rc = -1
            try:
                self.game_proc = subprocess.Popen(cmd, cwd=str(rt / "linux"), env=env)
                rc = self.game_proc.wait()
            except Exception as e:
                self.append_log(f"Başlatma hatası: {e}\n")
            finally:
                self.game_proc = None

            self.append_log(f"\nOyun kapandı (çıkış kodu: {rc}).\n")
            if PLAY_LOG.is_file():
                an = subprocess.run(
                    [sys.executable, "-B", str(SCRIPT_DIR / "analyze-run.py"), str(PLAY_LOG)],
                    text=True,
                    capture_output=True,
                )
                self.append_log("\n=== Oturum Analizi ===\n" + (an.stdout or "") + (an.stderr or ""))

            def done_ui() -> bool:
                self.launch_btn.set_sensitive(True)
                self.launch_btn.set_label("Oyunu Başlat")
                self.setup_btn.set_sensitive(True)
                self._set_ini_editable(True)
                self.refresh_all()
                self.toast("Oturum bitti — analiz günlüğe yazıldı")
                return False

            GLib.idle_add(done_ui)

        threading.Thread(target=waiter, daemon=True).start()


class TuxlarpApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self) -> None:
        win = self.props.active_window
        if not win:
            win = TuxlarpWindow(self)
        win.present()


def main() -> int:
    app = TuxlarpApp()
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
