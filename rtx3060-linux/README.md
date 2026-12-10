<p align="center">
  <img src="assets/tuxlarp-logo.png" alt="TuxLARP Logo" width="340" />
</p>

# TuxLARP (`rtx3060-linux/`)

Linux'ta `larp` çalıştırırken her seferinde env değişkeni, `settings.ini` ve log kurcalamamak için yazdığım GTK4/Libadwaita arayüzü ve yardımcı scriptler burada duruyor :D

### Klasörde ne var?

- `tuxlarp` / `tuxlarp.py`: Ana başlatıcı uygulaması (`Başlat`, `Grafik`, `Motor`, `Ölçüm` sekmeleri, `lsfg-vk` / DLSS / runtime seçimi, log analizi).
- `i18n.py`: Arayüz çevirileri (TR, EN, DE, ES, RU, PT).
- `discord_rpc.py`: Ek paket olmadan Linux `discord-ipc` socket'i üzerinden Discord Rich Presence.
- `settings_presets.py` + `presets/*.ini`: `settings.ini` presetleri, snapshot yedekleme ve F10 menüsüyle uyumlu import/export.
- `apply-rtx3060-quality-settings.py`: Komut satırından hızlı `settings.ini` ayarı basmak için.
- `analyze-run.py`: `play.log` dosyalarından FPS, `preparing`, draw call ve VRAM özeti çıkarıyor (`--json` da var).
- `profile-rtx3060-16gb.env` / `launch-*.sh` / `linux-16gb-tune.sh`: Arayüzsüz terminalden açmak isteyenler için env profili ve 16 GB RAM/zram ayar scripti.
- `install-desktop.sh`: Uygulama menüsüne `TuxLARP` kısayolu ve ikon ekler.

Çalıştırmak için:
```bash
bash install-desktop.sh
./tuxlarp
```
