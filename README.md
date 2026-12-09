<p align="center">
  <img src="rtx3060-linux/assets/tuxlarp-logo.png" alt="TuxLARP Logo" width="520" />
</p>

<h1 align="center">TuxLARP — Düşük-Orta Segment Linux GTA VI (LARP) Optimize Fork & Kontrol Merkezi</h1>

<p align="center">
  <strong>GTA VI (Xbox Series S|X) için düşük ve orta segment Linux / Proton / vkd3d-proton sistemlerde maksimum akıcılık, görsel doğruluk ve yerel Libadwaita başlatıcı</strong><br/>
  Taban: <a href="https://github.com/larpcity/larp/releases/tag/v1.3.0"><code>larpcity/larp v1.3.0</code></a> • Ana Dal: <code>rtx3060-linux</code> (Build v10 — v1.3.0 + GPU RT + Stutter/VRAM) • Eski Yedek: <code>backup-v1.2.6-rc2</code>
</p>

---

> [!IMPORTANT]
> Bu repo oyun dosyası, binary veya telifli varlık **içermez**. Tamamen [larpcity/larp](https://github.com/larpcity/larp) açık kaynak (`GPL-3.0-or-later`) projesinin **düşük ve orta segment Linux PC'ler** (8–12 GB VRAM, 6–8 çekirdekli işlemci, 16 GB RAM + zram) için optimize edilmiş çatallaması ve **TuxLARP** (GTK4 + Libadwaita) arayüzüdür. Orijinal upstream dokümantasyonu için [README.upstream.md](README.upstream.md) dosyasına bakın.

> [!NOTE]
> **Test Edilen Referans Sistem (Tested Reference Hardware):** Tüm canlı ölçümler ve 19.073 shader doğrulamaları **NVIDIA RTX 3060 12 GB (Ampere, ReBAR açık) + AMD Ryzen 5 3600 (6C/12T) + 16 GB DDR4 + zram + CachyOS Linux (GE-Proton11-17)** üzerinde yapılmıştır. Yapılan GPU/CPU/VRAM/stutter optimizasyonları benzer tüm düşük-orta segment Linux sistemlere doğrudan fayda sağlar.

---

## Öne Çıkanlar

### 1. TuxLARP v3 — Native GTK4 + Libadwaita Kontrol Merkezi (`rtx3060-linux/tuxlarp`)
- **4 Sekmeli Modern Arayüz:** `Başlat`, `Grafik`, `Motor`, `Ölçüm`
- **Anlık 6 Dil Desteği:** Üst çubuktan yeniden başlatmadan **Türkçe (`TR`), English (`EN`), Deutsch (`DE`), Español (`ES`), Русский (`RU`), Português (`PT`)**
- **Tek Tık Kurulum & Güncelleme:** Resmî `v1.3.0` Linux FULL arşivinden DLSS / Streamline 2.14.16 / MFG DLL'lerini SHA-256 doğrulamalı indirir, derlenmiş `larp.exe` + özel gölge/RT DXIL'leri atomik olarak yerleştirir.
- **Düşük-Orta Segment Linux Grafik Presetleri & F10 Import/Export:**
  - `rtx3060-sweetspot.ini` *(Dengeli — Önerilen)*, `rtx3060-max-fps.ini` *(Yüksek FPS)*, `rtx3060-visual.ini` *(12 GB+ VRAM Ultra)*, `series-s-clean-default.ini`
  - Tek tık **Varsayılanı Kaydet / Geri Yükle (Snapshot)** ve oyun içi **F10 → Export / Import (`[larp-settings] v1`)** ile %100 uyumlu `.ini` paylaşımı.
- **Gelişmiş (Opsiyonel) Seçenekler:** `Xbox Series S` / `Series X` konsol seçici, özel çıkış çözünürlüğü (`1920x1080`, `1664x936`, `1600x900`, `1280x720`, `2560x1440`, özel `WxH`), ve **Eski Build v3 (`v1.2.6-rc.2`)** tek tıkla geri dönüş seçicisi.
- **Yerel Linux Discord Rich Presence:** Sıfır ek paketli Unix IPC (`discord-ipc-0..9`) — oynarken canlı oyun durumu, FPS, DLSS modu, FG 2× ve geçen süreyi gösterir.
- **A/B Benchmark & Salt-Okunur Önbellek İnceleyici:** `work/ab-runs/*.log` ve `play.log` kayıtlarını saf oynanış fark tablosuyla karşılaştırır; `~/.cache/larp/` disk kullanımını hiçbir dosyayı silmeden gösterir.

### 2. Motor & Shader Optimizasyonları (Build v10 — Resmî `v1.3.0` Final + `Cache: NONE` GPU RT & Stutter/VRAM Paketi)
- **Build v10 Yenilikleri (`Cache: NONE` — mevcut 19K shader önbelleği %100 korunur):**
  - **Sertleştirilmiş `#3765` (GPU RT & Gölge Hızlandırma):** Tüm 386 `RayQuery` çağrısında `RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES` (`RAY_FLAG_FORCE_OPAQUE` / `force_opaque()` korunarak) + vektörize `trace_shadow_rays.hlsli` (53 güncellenmiş `.compute.dxil`, 0 oyun shader önbelleği kaybı)
  - **Sertleştirilmiş `#3728` Güvenli Çekirdek + `92d7ec7`:** Buffer descriptor yazımlarında gereksiz `mark_changed` atlama, kilitsiz `is_buffer` bitmap'i ve sıfır-tahsisli yerinde global bariyer tekilleştirme (`FULL` birleştirme + `orders_indirect`)
  - **CPU Kayıt & Kilit Azaltma:** Çizim durumu tekilleştirme (`State::set_again` tam sıfırlamalı), `stated_many`, TLS izleme, `shadow::KEPT` 16→32 MTF, kilitsiz chunk-stealing `WideBatch` (`ChunkDone` RAII) ve kilitsiz `DONE_WAITERS` / `HEAP_NONEMPTY` / `order.every_run` hızlı yolu (Wine `Method::Pipeline` uyumu korunarak)
  - **Stutter & 16 GB RAM / VRAM Sertleştirmesi:** Bütçeli reaper (`REAPER_ENTRY_BUDGET=4096`) + `ReaperBatch` TLS yeniden kullanımı, boşta allocator budama (`allocators::trim_idle`), 112 MiB tavanlı `HostList` yedek havuzu, `ownedslab` free-list, 512-byte hizalı staging (`#4042` ReBAR korunarak), `PlacedPin` + atomik `epoch` TLS önbelleği, `KeptSlots<T>` ve bellek sızıntısı fix'leri (`JOURNAL`/`FILLED`/`LAST_SET`, kalıcı yazım sonrası container serbest bırakma)
- **Resmî `v1.3.0` Final (`Cache: NONE`):**
  - **`#3838`:** Streamline DLSS Frame Generation araç tamponu/tekerlek titreme (flicker) fix'i (`DLSS-G` kamerayı tekrar alır)
  - **`#3844` / `#4031` & `#3546`:** ~30 dakika sonrası descriptor table `index out of bounds` crash fix'i ve `rectangles()` `u64` vertex taşma koruması
  - **Linux/AMD + Teşhis:** AMD Linux'ta FSR Frame Gen için otomatik Windows 11 prefix ayarı (`LARP_WIN11=0` ile kapatılabilir), Proton Experimental frame-0 teşhisi (`#4000`), eksik DLSS/FSR uyarısı (`#4191`), sistem/GPU başlıklı `play.log` & `zip-logs`, crash register dökümü (`#3345`)
- **NVIDIA Ampere GPU Fast-Path (Build v8+'de varsayılan AÇIK):**
  - `LARP_HOST_FLOAT=1` (`#484`/`#3354`) + `LARP_SHADER_NATIVE16=1` (`#3670`) + `#3883` (`retype_float_phis`) + `#3887` (`simplify_guarded_uses`) + `#3832` (`cube _cl`) + `#3720` (inline `gfx10::Words`)
  - 19.073 gerçek GTA VI shader corpus testinde **0 panic** (`19.068 ok / 5 err / 0 panic`) ve toplam DXIL boyutunda **`-30,48 MB (-%3,50)`** küçülme!
- **Görsel & Proton/NVIDIA Doğruluğu:**
  - `#3121`, `#2941`, `#3096`, `#3958` (32-lane NVIDIA güneş & yerel ışık gölgeleri)
  - `#3249` (NVIDIA/Proton ıslak zemin/su kırmızı-pembe parlama & NaN blok fix'i)
  - `#4059` + `#3251` (SSR 4×4 araç boyası/cam yansımaları), `#2180` (küp yansıma LOD 0), `#3813` (`RAY_FLAG_FORCE_OPAQUE`), `#521` (ScreenProbes & `QuadReadLaneAt` NaN)
  - `#4195` (Wine Borderless Fullscreen `WS_POPUP`), `#4193` (Wine `d3dcompiler_47` RT shader uyumu), `#4181` (**Native First-Person Modu** + 19 kamera ayarı)
- **GPU Kuyruk, RT & Bellek Akıcılığı:**
  - Sertleştirilmiş **`#3945`** (kuyruk birleştirme, hedefli stack-backed UAV/buffer bariyerleri, vektörize card shader'lar, DLSS-FG bariyer gruplama)
  - **`#1881`** (Ryzen 5 3600 Zen 2 için **256-bit AVX2 SIMD rANS BCPack** açma — 3–5× daha hızlı doku/varlık akışı)
  - **`#3900`** (sadece değişen buffer aralıklarını yükleme — `copies` 16,5 MB → **0,1–0,3 MB**!)
  - **`#2335` + `#2004` + `#4021` + `#1444`/`#3497`** (`rt_counts` DEFAULT VRAM, NaN/Inf BLAS vertex temizliği, NVIDIA/Wine compaction crash fix)
  - **`#4196` + `#3634` + `#2640` + `#2420`** (16 GiB Wine alias-pool eşiği, kaba mip tekilleştirme, lock-free ended-view temizliği, lazy depth UAV)
  - **CPU Kayıt Paketi (`#4219`, `#4212`, `#4230`, `#4237`, `#4234`, `#4178`, `#4176`, `#3740`, `#1229`, `#1733`, `#1209`, `#4083`, `#2131`)** + `LARP_RESPECT_INI=1` (F10 menüsü tamamen açık!)

---

## Gerçek Ölçülmüş Sonuçlar (Test Edilen Sistem: RTX 3060 12 GB ReBAR + Ryzen 5 3600 + 16 GB DDR4 + CachyOS)

| Koşu (Saf Oynanış `>=4000 draw`, FG hariç temel FPS) | Mod / Sahne | Temel FPS (Ortanca) | p99 Kare | `>250 ms` Donma | CPU `preparing` | `copies` | Tepe VRAM |
|---|---|---:|---:|---:|---:|---:|---:|
| İlk Baseline (`v1.2.6-rc.2` stok) | `Performance (544p)` | `16,3 fps` | — | `%9,1` (max `381,7 ms`) | `9,2 ms` | `~16 MB` | `9,4 GB` |
| Build v3 (`v1.2.6-rc.2` optimize) | `Quality (720p)` (+%76,5 px) | `15,9 fps` | — | **`%0,0`** (max `146,5 ms`) | `6,3 ms` | — | `9,0 GB` |
| Build v4 (`v1.3.0-rc.1` tabanı) | `Balanced (624p)` | `17,8 fps` | `71,1 ms` | **`%0,0`** (max **`96,9 ms`**) | `8,3 ms` | `~5 ms` | `8,6 GB` |
| Build v7 (`Cache: NONE` + `#3945` + `#3900` + `#1881`) | `Performance (544p)` (~5.581 draw) | `17,0 fps` *(yol: `23–28`)* | `75,2 ms` | **`%0,0`** (max `103,9 ms`) | `10,5 ms` *(yol: `2,8–4,4`)* | **`0,1 ms / 0,2 MB`** | **`7,5 GB`** |
| **Build v8 (`GPU Fast-Path ON`)** | `Performance (544p)` (~5.570 draw) | **`20,1 fps` (+%18,2!)** *(yol: `26,1`, tepe `33,2`)* | **`66,5 ms`** | **1. açılış sonrası 0** | **`7,8 ms`** | **`0,1 ms / 0,3 MB`** | **`7,7 GB`** |

*(2× NVIDIA Streamline `2.14.16` DLSS Frame Generation ile ekranda **40–60+ FPS** akıcılık.)*

---

## Hızlı Kurulum ve Kullanım

### 1. Depoyu İndir
```bash
# GitHub
git clone -b rtx3060-linux https://github.com/Fuwia/tuxlarp.git
cd tuxlarp

# veya Gitea aynası
git clone -b rtx3060-linux https://git.cukdev.com/emir/tuxlarp.git
cd tuxlarp
```

### 2. Kaynaktan Derle *(İsteğe bağlı — yerel `larp.exe` + DXIL için)*
```bash
bash linux/build.sh
```

### 3. TuxLARP Arayüzünü Başlat ve Masaüstü Kısayolunu Kur
```bash
bash rtx3060-linux/install-desktop.sh
./rtx3060-linux/tuxlarp
```
1. İlk kurulumda **`Otomatik Kur / Onar`** tuşuna basın *(resmî `v1.3.0` Linux DLSS/Streamline/MFG DLL'lerini ve Build v10 dosyalarını otomatik kurar)*.
2. **Grafik** sekmesinden `RTX 3060 Dengeli Görsel + FPS` veya `Yüksek FPS` presetini seçip uygulayın.
3. **Başlat** sekmesinden DLSS modunuzu seçip **`Oyunu Başlat`**'a tıklayın.

> [!TIP]
> **Eski kararlı sürüme dönmek isterseniz:** TuxLARP'ta `Runtime Sürümü` menüsünden veya git üzerinden `git checkout backup-v1.2.6-rc2` (`v1.2.6-rc.2-build-v3` etiketi) ile eski sürüme tek tıkla dönebilirsiniz.

---

## Kaynaklar & Teşekkür (Credits)
- **Upstream Çekirdek:** [larpcity/larp](https://github.com/larpcity/larp) (`GPL-3.0-or-later`) ve katkıda bulunan tüm PR geliştiricileri (`#432`, `#484`, `#521`, `#772`, `#995`, `#1209`, `#1229`, `#1444`, `#1733`, `#1881`, `#2004`, `#2131`, `#2180`, `#2253`, `#2335`, `#2420`, `#2640`, `#2941`, `#3010`, `#3091`, `#3092`, `#3096`, `#3099`, `#3118`, `#3121`, `#3249`, `#3251`, `#3354`, `#3497`, `#3634`, `#3670`, `#3720`, `#3728`, `#3740`, `#3765`, `#3813`, `#3832`, `#3883`, `#3887`, `#3900`, `#3906`, `#3908`, `#3945`, `#3951`, `#3958`, `#3986`, `#3987`, `#4021`, `#4042`, `#4059`, `#4083`, `#4176`, `#4178`, `#4181`, `#4193`, `#4195`, `#4196`, `#4212`, `#4219`, `#4230`, `#4234`, `#4237`).
- **Linux Çalıştırma Katmanı:** Valve Proton / GE-Proton & `vkd3d-proton`.
- **Upscaling & Frame Generation:** NVIDIA DLSS & Streamline SDK (kullanıcı kurulumunda resmî paketlerden otomatik çekilir).

## Lisans
Bu proje upstream [larpcity/larp](https://github.com/larpcity/larp) ile aynı şekilde **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** altında lisanslanmıştır.
