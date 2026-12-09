# `rtx3060-linux/` — Tuxlarp v2 GUI, Yardımcı Script'ler ve Profiller (Build v8 — GPU Fast-Path)

Kurulum, BIOS ReBAR, GE-Proton11-17, derleme, `settings.ini` profili (60 FPS + yerel `-1,5` netlik + görsel kayıpsız GPU ayarları), Build v8 (varsayılan AÇIK **NVIDIA Ampere GPU Fast-Path `HOST_FLOAT=1` + `NATIVE16=1`**, `#3883`/`#3887`/`#3832`/`#3720`, CPU/VRAM paketi, Build v7 canlı `23–28` temel / `46–56` FG 2× FPS ve `backup-v1.2.6-rc2` yedek dalı) için ana rehbere bakın: **[`../README.md`](../README.md)**.

### Hızlı Referans

| Dosya | Kullanım |
|---|---|
| `tuxlarp` / `tuxlarp.py` | `./rtx3060-linux/tuxlarp` *(3-sekmeli GTK4 + Libadwaita başlatıcı: `Başlat`, `Ayarlar` hızlı `settings.ini` + GPU Fast-Path, `Ölçüm & Önbellek` A/B + salt-okunur önbellek inceleyici)* |
| `install-desktop.sh` | `./rtx3060-linux/install-desktop.sh` *(uygulama menüsü kısayolu)* |
| `linux-16gb-tune.sh` | `sudo bash rtx3060-linux/linux-16gb-tune.sh` |
| `apply-rtx3060-quality-settings.py` | `python3 rtx3060-linux/apply-rtx3060-quality-settings.py --profile quality\|balanced\|performance\|restore` veya `--set KEY=VALUE` |
| `launch-quality.sh` | `LARP_RUNTIME_DIR=/yol/runtime ./rtx3060-linux/launch-quality.sh /yol/game_scarlett_master.exe` |
| `launch-balanced.sh` | `LARP_RUNTIME_DIR=/yol/runtime ./rtx3060-linux/launch-balanced.sh /yol/game_scarlett_master.exe` |
| `profile-rtx3060-16gb.env` | Başlatıcıların otomatik yüklediği doğrulanmış `LARP_*` / `VKD3D_CONFIG` profili (`LARP_RESPECT_INI=1` dahil) |
| `analyze-run.py` | `python3 rtx3060-linux/analyze-run.py [--json] [logA [logB]]` |
