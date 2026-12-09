#!/usr/bin/env bash
set -euo pipefail

# LARP rtx3060-linux (v1.3.0-linux-rc.1 / Build v8 — GPU Fast-Path) — DLSS Quality (1280x720 -> 1920x1080) başlatıcı
# Kullanım:
#   ./rtx3060-linux/launch-quality.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
# veya:
#   GAME_EXE="/yol/game_scarlett_master.exe" ./rtx3060-linux/launch-quality.sh
# İsteğe bağlı NVIDIA Ampere GPU Fast-Path (ayrı ~7,5 GB önbellek):
#   LARP_HOST_FLOAT=1 LARP_SHADER_NATIVE16=1 ./rtx3060-linux/launch-quality.sh "/yol/game_scarlett_master.exe"

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd -P)

GAME_EXE="${1:-${GAME_EXE:-}}"
if [[ -z "$GAME_EXE" || ! -f "$GAME_EXE" ]]; then
    echo "Kullanım: $0 \"/yol/game_scarlett_master.exe\" [ek run.sh argümanları]" >&2
    echo "Veya ortam değişkeni ile: GAME_EXE=\"/yol/game_scarlett_master.exe\" $0" >&2
    exit 1
fi
if [[ $# -ge 1 ]]; then
    shift
fi

# 0) GE-Proton11-17+ otomatik algılama (GE-Proton11-14'teki Xid 109 hatasını önler)
if [[ -z "${PROTONPATH:-}" ]]; then
    ge17="$HOME/.local/share/Steam/compatibilitytools.d/GE-Proton11-17-x86_64"
    if [[ -d "$ge17" ]]; then
        export PROTONPATH="$ge17"
    else
        export PROTONPATH="$HOME/.local/share/Steam/compatibilitytools.d/Proton-GE Latest"
    fi
fi

# 1) Doğrulanmış RTX 3060 + 16 GB RAM + Zen 2 ortam profilini yükle (F10 kilitsiz: LARP_RESPECT_INI=1)
set -a
# shellcheck source=/dev/null
source "$SCRIPT_DIR/profile-rtx3060-16gb.env"
set +a
export LARP_RESPECT_INI="${LARP_RESPECT_INI:-1}"

# 2) DLSS / runtime dizinleri
RUNTIME_DIR="${LARP_RUNTIME_DIR:-$REPO_ROOT}"
if [[ -d "$RUNTIME_DIR/bin/dlss" && -z "${LARP_LINUX_DLSS_DIR:-}" ]]; then
    export LARP_LINUX_DLSS_DIR="$RUNTIME_DIR/bin/dlss"
fi

# 3) F10 menüsünü kilitlemeden yalnızca başlangıç öncesi upscaler_mode=quality ayarla
#    (#3064: oyun içinde canlı DLSS modu değiştirmekten kaçının.)
if [[ -z "${LARP_UPSCALER_SCALE:-}" && "${LARP_KEEP_INI_MODE:-0}" != "1" ]]; then
    if [[ -f "$HOME/.local/share/larp/data/7952987A/settings.ini" ]]; then
        python3 "$SCRIPT_DIR/apply-rtx3060-quality-settings.py" --set-mode quality --quiet || true
    fi
fi

unset LARP_PIPELINE_WAIT_MS LARP_XMA_PRIORITY LARP_CARD_TIMES 2>/dev/null || true

set +e
(cd -- "$RUNTIME_DIR/linux" && ./run.sh --gpu nvidia "$@" "$GAME_EXE" -- --console series-s)
rc=$?
set -e

if [[ -s "$HOME/.local/share/larp/play.log" ]]; then
    echo "=== Oturum Özeti (~/.local/share/larp/play.log) ==="
    python3 "$SCRIPT_DIR/analyze-run.py" "$HOME/.local/share/larp/play.log" || true
fi
exit "$rc"
