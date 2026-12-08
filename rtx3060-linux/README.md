# `rtx3060-linux/` — Yardımcı Script'ler ve Profiller

Kurulum, BIOS ReBAR, GE-Proton11-17, derleme, `settings.ini` profili ve ölçülen tüm sonuçlar için ana rehbere bakın: **[`../README.md`](../README.md)**.

### Hızlı Referans

| Dosya | Kullanım |
|---|---|
| `linux-16gb-tune.sh` | `sudo bash rtx3060-linux/linux-16gb-tune.sh` |
| `apply-rtx3060-quality-settings.py` | `python3 rtx3060-linux/apply-rtx3060-quality-settings.py --profile quality\|balanced\|restore` |
| `launch-quality.sh` | `LARP_RUNTIME_DIR=/yol/runtime ./rtx3060-linux/launch-quality.sh /yol/game_scarlett_master.exe` |
| `launch-balanced.sh` | `LARP_RUNTIME_DIR=/yol/runtime ./rtx3060-linux/launch-balanced.sh /yol/game_scarlett_master.exe` |
| `profile-rtx3060-16gb.env` | Başlatıcıların otomatik yüklediği doğrulanmış `LARP_*` / `VKD3D_CONFIG` profili |
| `analyze-run.py` | `python3 rtx3060-linux/analyze-run.py ~/.local/share/larp/play.log` |
