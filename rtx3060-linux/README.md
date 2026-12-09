<p align="center">
  <img src="assets/tuxlarp-logo.png" alt="TuxLARP Logo" width="380" />
</p>

# TuxLARP — Linux Kontrol Merkezi & Araçlar

Bu klasör **TuxLARP v3** native GTK4 + Libadwaita uygulamasını ve düşük-orta segment Linux optimizasyon betiklerini içerir *(Referans test sistemi: RTX 3060 12 GB + Ryzen 5 3600 + 16 GB RAM + CachyOS)*:

- **`tuxlarp` / `tuxlarp.py`**: 4 sekmeli (`Başlat`, `Grafik`, `Motor`, `Ölçüm`) Libadwaita arayüzü, 6 dil desteği (`TR`/`EN`/`DE`/`ES`/`RU`/`PT`), yerel Discord Rich Presence ve A/B benchmark karşılaştırıcısı.
- **`i18n.py`**: Anlık çoklu dil sözlüğü.
- **`discord_rpc.py`**: Sıfır bağımlılıklı yerel Linux Unix IPC (`discord-ipc-0..9`) Discord Rich Presence istemcisi.
- **`settings_presets.py` + `presets/*.ini`**: 104 oyun içi ayarı doğrulayan, F10 `Export / Import` (`[larp-settings] v1`) ile %100 uyumlu RTX 3060 12 GB grafik preset motoru ve varsayılan yedek (snapshot) yöneticisi.
- **`apply-rtx3060-quality-settings.py`**: `settings.ini` profil ve hızlı ince ayar güncelleyici.
- **`analyze-run.py`**: `play.log` ve `work/ab-runs/*.log` saf oynanış telemetri analizörü (`--json` destekli).
- **`profile-rtx3060-16gb.env` / `launch-quality.sh` / `launch-balanced.sh` / `linux-16gb-tune.sh`**: Ortam profilleri, CLI başlatıcılar ve geçici 16 GB RAM/zram/NVMe çekirdek ayarı.
- **`install-desktop.sh`**: Neon `TuxLARP` simgesi (`assets/tuxlarp-icon.png`) ile `~/.local/share/applications/tuxlarp.desktop` kurar.
