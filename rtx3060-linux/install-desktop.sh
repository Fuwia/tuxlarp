#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS_DIR"

DESKTOP_FILE="$APPS_DIR/tuxlarp.desktop"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Tuxlarp
Comment=RTX 3060 12 GB Linux GTA VI (LARP) Optimize Başlatıcı — Quality / Balanced / Performance
Exec=$SCRIPT_DIR/tuxlarp
Icon=applications-games
Terminal=false
Categories=Game;Utility;
Keywords=GTA;LARP;DLSS;RTX3060;Proton;
StartupWMClass=com.cukdev.Tuxlarp
EOF

chmod +x "$SCRIPT_DIR/tuxlarp" "$SCRIPT_DIR/tuxlarp.py"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo "Kuruldu: $DESKTOP_FILE"
