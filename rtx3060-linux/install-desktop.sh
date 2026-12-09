#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
mkdir -p "$APP_DIR" "$ICON_DIR"

ICON_NAME="applications-games"
if [[ -f "$SCRIPT_DIR/assets/tuxlarp-icon.png" ]]; then
  cp -f "$SCRIPT_DIR/assets/tuxlarp-icon.png" "$ICON_DIR/tuxlarp.png"
  ICON_NAME="tuxlarp"
fi

cat > "$APP_DIR/tuxlarp.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TuxLARP
Comment=Düşük-Orta Segment Linux GTA VI (LARP) Optimize Başlatıcı & Kontrol Merkezi
Exec=$SCRIPT_DIR/tuxlarp
Icon=$ICON_NAME
Terminal=false
Categories=Game;Utility;
Keywords=GTA;GTAVI;LARP;TuxLARP;DLSS;NVIDIA;Proton;
StartupWMClass=com.cukdev.Tuxlarp
EOF

chmod +x "$SCRIPT_DIR/tuxlarp" "$SCRIPT_DIR/tuxlarp.py"
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
echo "Kuruldu: $APP_DIR/tuxlarp.desktop (icon: $ICON_NAME)"
