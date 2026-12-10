<p align="center">
  <img src="rtx3060-linux/assets/tuxlarp-logo.png" alt="TuxLARP Logo" width="460" />
</p>

<h1 align="center">TuxLARP</h1>

<p align="center">
  Linux'ta GTA VI'yı (<code>larpcity/larp</code>) orta seviye bir PC'de adamakıllı oynayabilmek için yaptığım fork ve GTK4/Libadwaita başlatıcı :D
</p>

---

Baştan söyleyeyim: bu repoda **oyun dosyası, exe veya telifli hiçbir şey yok**. Kendi oyun dosyalarını kendin koyman gerekiyor. Her şey açık kaynaklı [larpcity/larp](https://github.com/larpcity/larp) (`GPL-3.0-or-later`) üzerine kurulu; orijinal upstream README için [README.upstream.md](README.upstream.md) dosyasına bakabilirsin.

## Neden böyle bir fork var?

Elimde **RTX 3060 12 GB (ReBAR açık) + Ryzen 5 3600 + 16 GB RAM** bir CachyOS makine var. Stok `larp` ile ilk açtığımda oyun 16 FPS civarında sürünüyor, ara sıra 300-400 ms donuyor ve 16 GB RAM yüzünden zram'a taşarken ses de takılıyordu.

Ben de upstream'de dağınık duran işe yarar GPU/CPU/stutter/bellek yamalarını tek tek deneyip (oyunu bozanları eleyip) bir araya getirdim, üstüne her seferinde terminalden env değişkeni yazmamak için kendi GTK4/Libadwaita arayüzümü (**TuxLARP**) yazdım. Benim donanımda test ediyorum ama 8-12 GB VRAM, 6-8 çekirdek CPU ve 16 GB RAM civarı herhangi bir Linux sistemde işine yarayacaktır.

## Dallar (Branches)

- `rtx3060-linux` / `rtx3060-linux-v1.3`: **TuxLARP** arayüzü, Linux profil/env ayarları, presetler ve kurulum scriptleri (burası).
- `tuxlarp-v1.3.1-clean`: Güncel **`v1.3.1-rc.3`** tabanlı optimize motor dalı (CPU draw/stutter/bellek yamaları, AVX2 BCPack, RT/gölge hızlandırmaları, shader optimizasyonları).
- `backup-v1.2.6-rc2`: Eski ama taş gibi çalışan `v1.2.6-rc.2` yedeği — yeni sürümde ters giden bir şey olursa dönmelik.

## TuxLARP'ta neler var?

Terminalde 25 tane `LARP_*` env yazmakla uğraşmamak için yaptığım ufak kontrol merkezi (`rtx3060-linux/tuxlarp`):

- **Başlat / Grafik / Motor / Ölçüm** diye 4 sekme var, üstten anında dil değişiyor (TR, EN, DE, ES, RU, PT).
- **Tek tık kurulum:** Resmî paketlerden DLSS / Streamline DLL'lerini çekip yerleştiriyor, eski runtime'a tek tıkla dönebiliyorsun.
- **Hazır grafik profilleri + F10 uyumu:** RTX 3060 için dengeli / yüksek FPS / görsel presetler var; oyun içi `F10` menüsüyle birebir uyumlu, bozarsan snapshot'tan geri alabiliyorsun.
- **`lsfg-vk` ve MFG desteği:** Lossless Scaling (`lsfg-vk` 2×) veya DLSS Frame Gen açıp kapatabiliyorsun.
- **Discord Rich Presence:** Ek kütüphane istemeden direkt Linux socket üzerinden Discord'da oynuyor bilgisini ve FPS'i gösteriyor.
- **Log & benchmark inceleme:** `play.log` dosyalarını okuyup FPS, `preparing`, draw call ve VRAM farklarını yan yana çıkarıyor.

## Motor tarafında neler değişti?

Upstream `larpcity/larp` üstüne performans ve stabilite için eklenen başlıca şeyler:

- **Stutter & 16 GB RAM:** Bütçeli reaper, boşta allocator temizliği, `heapscatter` ile `copies` yükünü 16 MB'dan `0.1-0.3 MB`'a düşürme, bellek sızıntısı düzeltmeleri, PipeWire/WinePulse + XMA ses önceliği ayarları.
- **CPU (özellikle 6 çekirdek için):** Ryzen Zen 2'de 256-bit AVX2 BCPack doku açma, kilitsiz shadow/pipeline yolları, descriptor ve komut kaydı hızlandırmaları, oyun içi `draw_scale` / `crowd` / `traffic` ayarları.
- **GPU & NVIDIA / Proton:** RT `RayQuery` ve gölge hızlandırmaları, NVIDIA FP32-safe shader bayrakları (`LARP_HOST_FLOAT`, `LARP_LOOP_EXIT`, `LARP_JOIN_EDGES`), `flat-vecs` ile çok daha hızlı shader derleme (~1 dakikada 89k pipeline).

## Kendi makinemdeki sonuçlar

Test makinesi: **RTX 3060 12 GB + Ryzen 5 3600 + 16 GB DDR4 + zram + CachyOS (`scx_lavd`, GE-Proton11-17)**

| Durum | Ayar | Baz FPS (FG hariç) | CPU `preparing` | `copies` | Not |
|---|---|---:|---:|---:|---|
| İlk hal (`v1.2.6` stok) | 1080p DLSS Perf | ~16 fps | 9.2 ms | ~16 MB | %9 civarı >250 ms donma |
| `v1.3.0` Build v8 | 1080p DLSS Perf | ~20 fps | 7.8 ms | 0.1 ms | Büyük donmalar bitti |
| **`v1.3.1` (`tuxlarp-v1.3.1-clean`)** | 936p DLSS Balanced | **22-26 fps** *(iç mekan 29 fps)* | **4.7-8.2 ms** | **0.1 ms** | `lsfg-vk 2x` ile 45-58 FPS akıcı |

*(Tabii şehirde kalabalık sahne vs. iç mekan çok fark ediyor, mucize beklemeyin ama RTX 3060'ta gayet oynanır hale geldi :D)*

## Kurulum

Depoyu çek:
```bash
git clone -b rtx3060-linux https://github.com/Fuwia/tuxlarp.git
cd tuxlarp
```

Masaüstü kısayolunu kurup başlatıcıyı aç:
```bash
bash rtx3060-linux/install-desktop.sh
./rtx3060-linux/tuxlarp
```

İlk açılışta **Otomatik Kur / Onar**'a bas, **Grafik** sekmesinden bir preset seç, sonra **Başlat**'a tıkla. Motoru kendin kaynaktan derlemek istersen `tuxlarp-v1.3.1-clean` dalında `bash linux/build.sh` çalıştırabilirsin.

Eski sürüme dönmek istersen arayüzdeki runtime menüsünden ya da `git checkout backup-v1.2.6-rc2` ile dönebilirsin.

## Teşekkür & Lisans

- Asıl emeğin sahibi [larpcity/larp](https://github.com/larpcity/larp) ekibi ve upstream'e PR gönderen herkes.
- Linux tarafında Valve Proton / GE-Proton, `vkd3d-proton`, `lsfg-vk` ve CachyOS (`scx_lavd`).
- Lisans upstream ile aynı: **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)**.
