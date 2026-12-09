#!/usr/bin/env python3
"""Tuxlarp — GTK4 + Libadwaita launcher & auto-setup for LARP (RTX 3060 Linux).

Features:
- Launch GTA VI (Series S via LARP) in DLSS Quality (1280x720), Balanced (1120x624),
  or Performance (960x544) with LARP_RESPECT_INI=1 so settings.ini & F10 stay unlocked
  while avoiding live #3064 mid-game resets.
- Runtime Version Switcher: 1-click toggle between v1.3.0-rc.1 Build v5 (new) and
  v1.2.6-rc.2 Build v3 (old backup), or any custom runtime folder.
- Opt-in NVIDIA Ampere GPU Fast-Path toggle (LARP_HOST_FLOAT=1 + LARP_SHADER_NATIVE16=1)
  using v1.3.0's isolated scoped cache (~7.5 GB separate cache; default cache stays intact).
- One-click Auto-Setup: downloads & SHA-256-verifies official LARP v1.3.0-linux-rc.1
  FULL runtime assets (DLSS / Streamline / MFG DLLs + linux/run.sh), atomically overlays
  locally compiled Build v5 larp.exe + shader-replace DXILs + fixed linux/run.sh, and
  applies the verified RTX 3060 settings.ini profile (with automatic backup + restore).
- Live hardware/runtime health checks (ReBAR BAR1, GE-Proton11-17+, DLLs, settings.ini),
  one-click 16 GB RAM/zram/NVMe tuning via pkexec, and post-session analyze-run.py summary.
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
REPO_ROOT = SCRIPT_DIR.parent
CONFIG_DIR = pathlib.Path.home() / ".config" / "tuxlarp"
CONFIG_PATH = CONFIG_DIR / "config.json"
DEFAULT_RUNTIME_DIR = pathlib.Path.home() / ".local" / "share" / "tuxlarp" / "runtime"
LARP_DATA_DIR = pathlib.Path.home() / ".local" / "share" / "larp"
SETTINGS_INI = LARP_DATA_DIR / "data" / "7952987A" / "settings.ini"
PLAY_LOG = LARP_DATA_DIR / "play.log"

V130_RELEASE_BASE = "https://github.com/larpcity/larp/releases/download/v1.3.0-linux-rc.1"
V130_FULL_ZIP = "larp-v1.3.0-linux-rc.1-linux-FULL.zip"
V130_FULL_ZIP_SHA256 = "188635e022ecaf763aa71d76ed272aac515723ae9dcdf79df28dac782daf9bdf"
V130_SHA256_TXT = "sha256.txt"

V130_RUNTIME_CANDIDATE = REPO_ROOT.parent / "v130-3060linux-runtime"
RC2_RUNTIME_CANDIDATE = REPO_ROOT.parent / "rc2-3060linux-runtime"

RUNTIME_PROFILES: list[tuple[str, str, str]] = [
    ("v130", "v1.3.0-rc.1 — Build v5 (Yeni)", "Önerilen (10 yeni PR, Native FP, F10 düzeltmesi)"),
    ("rc2", "v1.2.6-rc.2 — Build v3 (Eski Yedek)", "Tek tıkla eski kararlı sürüme dönüş"),
    ("custom", "Özel Runtime Klasörü", "Aşağıdaki klasör seçiciden belirlenen yol"),
]

DLSS_MODES: list[tuple[str, str, str]] = [
    ("quality", "DLSS Quality — 1280×720 → 1080p", "En net görüntü (önerilen)"),
    ("balanced", "DLSS Balanced — 1120×624 → 1080p", "Netlik ve FPS dengesi"),
    ("performance", "DLSS Performance — 960×544 → 1080p", "En yüksek temel FPS"),
]

# Updated replacement shaders from Build v2 + v3/v4/v5 (34 total)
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
        # Prefer GE-Proton11-17+ sorted newest first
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
        "mode": "quality",
        "runtime_profile": det_profile,
        "game_exe": detect_game_exe(),
        "runtime_dir": det_runtime,
        "proton_dir": detect_proton_dir(),
        "mfg_unlocker": True,
        "ampere_shader_opt": True,
        "gpu_fast_path": False,
        "ram16_guard": True,
        "prep_profile": True,
    }
    if CONFIG_PATH.is_file():
        try:
            saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                had_profile = "runtime_profile" in saved
                defaults.update(saved)
                # Smooth migration from Build v3 config: default to v1.3.0 Build v5 when present
                if not had_profile and V130_RUNTIME_CANDIDATE.is_dir():
                    defaults["runtime_profile"] = "v130"
                    defaults["runtime_dir"] = str(V130_RUNTIME_CANDIDATE)
                elif not had_profile:
                    defaults["runtime_profile"] = infer_runtime_profile(str(defaults.get("runtime_dir", "")))
        except Exception:
            pass
    # Fill empty paths with fresh auto-detection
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


def read_ini_mode() -> tuple[str | None, bool]:
    has_bak = SETTINGS_INI.with_name(SETTINGS_INI.name + ".bak-before-quality").is_file()
    if not SETTINGS_INI.is_file():
        return None, has_bak
    try:
        for line in SETTINGS_INI.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^\s*upscaler_mode\s*=\s*(\S+)", line)
            if m:
                return m.group(1), has_bak
    except Exception:
        pass
    return None, has_bak


def parse_env_file(path: pathlib.Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.is_file():
        return env
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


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
        self.set_default_size(700, 820)
        self.cfg = load_config()
        self.game_proc: subprocess.Popen[bytes] | None = None
        self.busy_setup = False
        self._syncing_runtime_ui = False

        # Root layout: ToastOverlay -> ToolbarView -> HeaderBar + PreferencesPage
        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        toolbar = Adw.ToolbarView()
        self.toast_overlay.set_child(toolbar)

        header = Adw.HeaderBar()
        title_widget = Adw.WindowTitle(title=APP_TITLE, subtitle="RTX 3060 12 GB • v1.3.0-rc.1 Build v5")
        header.set_title_widget(title_widget)

        refresh_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Sistem ve DLL durumunu yenile")
        refresh_btn.connect("clicked", lambda *_: self.refresh_health())
        header.pack_end(refresh_btn)

        toolbar.add_top_bar(header)

        page = Adw.PreferencesPage()
        toolbar.set_content(page)

        # ── 1) Quick Launch Group ────────────────────────────────────────────
        launch_group = Adw.PreferencesGroup(
            title="Hızlı Başlatma",
            description="Runtime sürümünü ve DLSS modunu seçip doğrudan başlatın. LARP_RESPECT_INI=1 ile F10 menüsü kilitsizdir; oyun içi canlı DLSS değişimi yapmayın (#3064).",
        )
        page.add(launch_group)

        self.runtime_combo = Adw.ComboRow(
            title="Runtime Sürümü",
            subtitle="Yeni Build v5 ile eski yedek Build v3 arasında tek tıkla geçiş",
        )
        rt_strings = Gtk.StringList.new([f"{label}  ({hint})" for _, label, hint in RUNTIME_PROFILES])
        self.runtime_combo.set_model(rt_strings)
        rt_idx = next((i for i, (k, _, _) in enumerate(RUNTIME_PROFILES) if k == self.cfg.get("runtime_profile")), 0)
        self.runtime_combo.set_selected(rt_idx)
        self.runtime_combo.connect("notify::selected", self.on_runtime_profile_changed)
        launch_group.add(self.runtime_combo)

        self.mode_combo = Adw.ComboRow(title="DLSS Çözünürlük Modu", subtitle="Başlatmadan önce settings.ini'ye otomatik işlenir")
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
        self.setup_btn.set_tooltip_text("Resmî v1.3.0-linux-rc.1 DLL'lerini (DLSS/Streamline/MFG), özel Build v5 larp.exe + shader'ları ve settings.ini profilini otomatik kurar")
        self.setup_btn.connect("clicked", self.on_auto_setup_clicked)
        btn_box.append(self.setup_btn)

        self.analyze_btn = Gtk.Button(label="Son Logu Analiz Et")
        self.analyze_btn.add_css_class("pill")
        self.analyze_btn.connect("clicked", self.on_analyze_clicked)
        btn_box.append(self.analyze_btn)

        launch_group.add(btn_box)

        # ── 2) Live System & Runtime Health Group ────────────────────────────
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

        # ── 3) Paths Group ───────────────────────────────────────────────────
        paths_group = Adw.PreferencesGroup(title="Dosya ve Klasör Yolları")
        page.add(paths_group)

        self.row_game = self._make_path_row("Oyun EXE (game_scarlett_master.exe)", self.cfg["game_exe"], self.on_pick_game_exe)
        self.row_runtime = self._make_path_row("LARP Runtime Klasörü", self.cfg["runtime_dir"], self.on_pick_runtime_dir)
        self.row_proton_path = self._make_path_row("Proton Klasörü", self.cfg["proton_dir"], self.on_pick_proton_dir)
        paths_group.add(self.row_game)
        paths_group.add(self.row_runtime)
        paths_group.add(self.row_proton_path)

        # ── 4) RTX 3060 Optimizations & Tools Group ──────────────────────────
        opt_group = Adw.PreferencesGroup(title="RTX 3060 12 GB & 16 GB RAM Ayarları")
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
            subtitle="LARP_HOST_FLOAT=1 + LARP_SHADER_NATIVE16=1 — İlk açılışta varsayılan önbelleği silmeden ayrı ~7,5 GB hızlı yol önbelleği oluşturur",
        )
        self.sw_fast_path.set_active(bool(self.cfg.get("gpu_fast_path", False)))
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

        # Settings.ini profile actions
        ini_actions_row = Adw.ActionRow(
            title="settings.ini Profilini Yönet",
            subtitle="Seçili DLSS modu + kalibresiz NIS kapalı + -0.5 texture bias + düşük etkili GPU tasarrufları",
        )
        ini_btn_box = Gtk.Box(spacing=6)
        ini_btn_box.set_valign(Gtk.Align.CENTER)
        apply_ini_btn = Gtk.Button(label="Profili Uygula")
        apply_ini_btn.connect("clicked", self.on_apply_ini_clicked)
        restore_ini_btn = Gtk.Button(label="Yedekten Geri Yükle")
        restore_ini_btn.connect("clicked", self.on_restore_ini_clicked)
        ini_btn_box.append(apply_ini_btn)
        ini_btn_box.append(restore_ini_btn)
        ini_actions_row.add_suffix(ini_btn_box)
        opt_group.add(ini_actions_row)

        # Linux 16 GB RAM kernel tune
        tune_row = Adw.ActionRow(
            title="16 GB RAM / zram / NVMe Çekirdek Ayarı",
            subtitle="Geçici (reboot ile sıfırlanır): swappiness=60, THP=madvise, NVMe=none (pkexec)",
        )
        tune_btn = Gtk.Button(label="Uygula")
        tune_btn.set_valign(Gtk.Align.CENTER)
        tune_btn.connect("clicked", self.on_linux_tune_clicked)
        tune_row.add_suffix(tune_btn)
        opt_group.add(tune_row)

        # Desktop entry install
        desk_row = Adw.ActionRow(
            title="Uygulama Menüsü Kısayolu",
            subtitle="~/.local/share/applications/tuxlarp.desktop dosyasını kurar",
        )
        desk_btn = Gtk.Button(label="Kısayol Kur")
        desk_btn.set_valign(Gtk.Align.CENTER)
        desk_btn.connect("clicked", self.on_install_desktop_clicked)
        desk_row.add_suffix(desk_btn)
        opt_group.add(desk_row)

        # ── 5) Live Output & Telemetry Log Group ─────────────────────────────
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

        self.refresh_health()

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

    def on_runtime_profile_changed(self, *_args: Any) -> None:
        if self._syncing_runtime_ui:
            return
        prof = self.selected_runtime_profile()
        self.cfg["runtime_profile"] = prof
        if prof in ("v130", "rc2"):
            self.cfg["runtime_dir"] = runtime_dir_for_profile(prof, self.cfg.get("runtime_dir", ""))
            self.row_runtime.set_subtitle(self.cfg["runtime_dir"])
        save_config(self.cfg)
        self.refresh_health()

    def on_mode_changed(self, *_args: Any) -> None:
        self.cfg["mode"] = self.selected_mode()
        save_config(self.cfg)

    def on_switch_changed(self, *_args: Any) -> None:
        self.cfg["mfg_unlocker"] = self.sw_mfg.get_active()
        self.cfg["ampere_shader_opt"] = self.sw_shader.get_active()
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
            prof_tag = "v1.3.0 Build v5" if self.selected_runtime_profile() == "v130" else (
                "v1.2.6-rc.2 Build v3 Yedek" if self.selected_runtime_profile() == "rc2" else rt.name
            )
            self._set_row_status(self.row_binary, "ok", f"Hazır ({prof_tag}) — larp.exe ({mb:.1f} MiB) + shader-replace + linux/run.sh")
        else:
            self._set_row_status(self.row_binary, "err", "Eksik — 'Otomatik Kur' ile v1.3.0-rc.1 runtime + Build v5 yerleştirin")

        # 5) settings.ini
        cur_mode, has_bak = read_ini_mode()
        if cur_mode:
            bak_txt = "yedek mevcut" if has_bak else "henüz yedeklenmedi"
            self._set_row_status(self.row_ini, "ok", f"Aktif upscaler_mode = {cur_mode} ({bak_txt})")
        else:
            self._set_row_status(self.row_ini, "warn", "settings.ini henüz yok ('Profili Uygula' ile oluşturulur)")

    def on_apply_ini_clicked(self, *_args: Any) -> None:
        mode = self.selected_mode()
        cmd = [sys.executable, str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        out = (proc.stdout or "") + (proc.stderr or "")
        self.append_log(f"$ {' '.join(cmd)}\n{out}\n", clear=True)
        self.refresh_health()
        if proc.returncode == 0:
            self.toast(f"settings.ini ({mode}) profili uygulandı")
        else:
            self.toast("settings.ini uygulanırken hata oluştu")

    def on_restore_ini_clicked(self, *_args: Any) -> None:
        cmd = [sys.executable, str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", "restore"]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        out = (proc.stdout or "") + (proc.stderr or "")
        self.append_log(f"$ {' '.join(cmd)}\n{out}\n", clear=True)
        self.refresh_health()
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
        cmd = [sys.executable, str(SCRIPT_DIR / "analyze-run.py"), str(PLAY_LOG)]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        self.append_log((proc.stdout or "") + (proc.stderr or ""), clear=True, expand=True)
        self.toast("Son oturum analizi güncellendi")

    def on_auto_setup_clicked(self, *_args: Any) -> None:
        if self.busy_setup:
            return
        if self.selected_runtime_profile() == "rc2":
            self.toast("Eski Build v3 yedeği korunur; Otomatik Kur için 'v1.3.0-rc.1 — Build v5' seçin")
            return
        self.busy_setup = True
        self.setup_btn.set_sensitive(False)
        self.launch_btn.set_sensitive(False)
        mode = self.selected_mode()
        rt = pathlib.Path(self.cfg["runtime_dir"])
        proton = pathlib.Path(self.cfg["proton_dir"])

        def finish(ok: bool, msg: str) -> bool:
            self.busy_setup = False
            self.setup_btn.set_sensitive(True)
            self.launch_btn.set_sensitive(self.game_proc is None)
            self.refresh_health()
            self.toast(msg)
            return False

        def worker() -> None:
            try:
                self.append_log(f"=== Tuxlarp Otomatik Kurulum (v1.3.0-linux-rc.1 / Build v5) ===\nHedef runtime: {rt}\n\n", clear=True)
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
                        # Also try release sha256.txt if published, else fall back to pinned release digest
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

                # Step 3: Atomically overlay locally compiled Build v5 larp.exe + updated DXILs + fixed linux/run.sh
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
                    self.append_log(f"3/4) Özel Build v5 larp.exe, {copied_dxil} güncellenmiş gölge/RT DXIL ve F10-uyumlu linux/run.sh atomik olarak yerleştirildi.\n")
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
                    [sys.executable, str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode],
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
        # Base verified profile from profile-rtx3060-16gb.env
        env.update(parse_env_file(SCRIPT_DIR / "profile-rtx3060-16gb.env"))

        # Keep settings.ini & F10 unlocked in linux/run.sh
        env["LARP_RESPECT_INI"] = "1"
        env["PROTONPATH"] = str(proton)
        if (rt / "bin/dlss").is_dir():
            env["LARP_LINUX_DLSS_DIR"] = str(rt / "bin/dlss")

        # Apply UI switches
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

        if self.sw_fast_path.get_active():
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

        # Never force-lock F10 settings or re-introduce bad flags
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
            self.toast("Önce game_scarlett_master.exe dosyasını seçin")
            return
        if not (rt / "linux/run.sh").is_file() or not (rt / "bin/larp.exe").is_file():
            self.toast("Runtime eksik — önce 'Otomatik Kur / Onar' çalıştırın")
            return
        if not (proton / "proton").is_file():
            self.toast("Geçerli bir GE-Proton11-17+ klasörü seçin")
            return

        # Pre-launch: update ONLY upscaler_mode in settings.ini (keeps F10 unlocked!)
        if SETTINGS_INI.is_file():
            subprocess.run(
                [sys.executable, str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--set-mode", mode, "--quiet"],
                check=False,
            )
        else:
            subprocess.run(
                [sys.executable, str(SCRIPT_DIR / "apply-rtx3060-quality-settings.py"), "--profile", mode],
                check=False,
            )

        env = self.build_launch_env(rt, proton)
        cmd = ["bash", "./run.sh", "--gpu", "nvidia", str(game_exe), "--", "--console", "series-s"]
        fast_path_txt = "AÇIK (HOST_FLOAT=1, NATIVE16=1)" if self.sw_fast_path.get_active() else "Kapalı"

        self.launch_btn.set_sensitive(False)
        self.launch_btn.set_label("Oyun Çalışıyor…")
        self.setup_btn.set_sensitive(False)
        self.append_log(
            f"=== Başlatılıyor: DLSS {mode.upper()} ===\n"
            f"Runtime   : {rt}\n"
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
                    [sys.executable, str(SCRIPT_DIR / "analyze-run.py"), str(PLAY_LOG)],
                    text=True,
                    capture_output=True,
                )
                self.append_log("\n=== Oturum Analizi ===\n" + (an.stdout or "") + (an.stderr or ""))

            def done_ui() -> bool:
                self.launch_btn.set_sensitive(True)
                self.launch_btn.set_label("Oyunu Başlat")
                self.setup_btn.set_sensitive(True)
                self.refresh_health()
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
