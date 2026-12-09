# LARP — RTX 3060 12 GB + Ryzen 5 3600 + 16 GB RAM (Linux) Optimize Sürümü

Bu depo, resmî [larpcity/larp](https://github.com/larpcity/larp) **`v1.3.0-linux-rc.1`** (`fcd3dfe`) sürümünün; **Linux + NVIDIA RTX 3060 12 GB (Ampere SM 8.6) + Ryzen 5 3600 (6C/12T) + 16 GB DDR4 RAM** donanımında **GTA VI (Xbox Series S profili)** için baştan sona optimize edilmiş özel fork'udur (**Build v8 — GPU Fast-Path**: `v1.3.0-linux-rc.1` tabanı + Build v3–v7 yamaları + **varsayılan AÇIK NVIDIA Ampere GPU Fast-Path (`HOST_FLOAT=1` + `NATIVE16=1`)** + **4 sağlam shader/çevirici PR'ı (`#3883`, `#3887`, `#3832`, `#3720`)** + **CPU/VRAM mikro paketi (`#1765`, `#2640`, `#2420`, `#3091`, `#3118`, `#3010`)**).

> - Eski `v1.2.6-linux-rc.2` (Build v3) yedeği `backup-v1.2.6-rc2` dalında korunur; **`Tuxlarp`** içindeki **Runtime Sürümü** seçicisinden tek tıkla eski sürüme dönebilirsiniz (eski yedekte Fast-Path otomatik kapanır).
> - Resmî upstream `v1.3.0-linux-rc.1` belgesi için: [`README.upstream.md`](README.upstream.md)

Ana hedefler:
1. **Sürüş stutter'ını kesmek** (CPU `preparing` sıçramalarını, `>100 ms` / `>250 ms` donmaları, arşiv/BCPack okuma darboğazlarını ve 16 GB RAM/zram baskısını ortadan kaldırmak).
2. **Linux + NVIDIA görsel bozulmalarını düzeltmek** (güneş/yerel ışık kareli gölgeleri, ıslak yüzey kırmızı/pembe parıltısı `#3249`, küp yansıma kırmızı parıltıları `#2180`, küp `_cl` kelepçesi `#3832`, araç boyası 4×4 SSR kareleri `#4059`, kalibresiz HDR sharpening haleleri).
3. **DLSS Performance (`960×544`, Build v7 canlı: `23–28` temel / `46–56` FG 2× FPS) veya DLSS Quality (`1280×720`)** ile akıcı oynanışı ve **araç yoğunluğunu hiç düşürmeden** korumak.

---

## Build v8 Yenilikleri (NVIDIA Ampere GPU Fast-Path Varsayılan AÇIK + Tek Seferlik Önbellek Paketi)

Build v7 canlı testinde `Performance + FG 2×` ile **`23–28` temel FPS (`46–56` FG 2× FPS), `copies 0,1 ms / 0,2 MB` ve `7477 MB VRAM`** ölçüldükten sonra, Build v8 tüm sağlam GPU shader/çevirici kazanımlarını tek seferlik Fast-Path önbellek ısınmasında toplar *(Build v8 canlı A/B FPS farkı ayrıca ölçülecektir)*:
- **NVIDIA Ampere GPU Fast-Path Varsayılan AÇIK (`LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1`):** `Tuxlarp`, `profile-rtx3060-16gb.env` ve v1.3.0 başlatıcılarında varsayılan açık gelir (istendiğinde `Tuxlarp` → **Ayarlar** sekmesinden kapatılabilir; eski Build v3 yedeğinde otomatik kapanır).
- **4 Sağlam Shader/Çevirici Optimizasyonu (`#3883`, `#3887`, `#3832`, `#3720`):**
  - `#3883` (`retype_float_phis` + float bitcast `select` katlama) ve `#3887` (`simplify_guarded_uses` — `guarded_facts.rs`) ile daha temiz DXIL üretimi.
  - `#3832`: Küp `_cl` en-düşük seviye kelepçesi görsel doğruluk düzeltmesi.
  - `#3720`: `gfx10::Instruction` dword'larını `Words` içinde satır içi tutarak daha hızlı shader çevirisi.
- **CPU / VRAM / Nesne Mikro Paketi (`#1765`, `#2640`, `#2420`, `#3091`, `#3118`, `#3010`):**
  - `#1765` (`object.rs` kilitsiz boşluk kontrolü, `O(log N)` private-data temizliği, `SetName` hızlı yol, `NAMED` sızıntı düzeltmesi), `#2420` (tembel depth UAV ayırma — VRAM tasarrufu), `#3091` (`xmem.rs` yürüme tamponu yeniden kullanımı), `#3118` (`heap_events.rs` kare başı scratch yeniden kullanımı), `#3010` (`pix/mod.rs` kısa UTF-16 stack hızlı yolu) ve `#2640` (parçalı `MadeStripe` bitmiş görünüm süpürme).

---

## Build v7 Yenilikleri (%100 `Cache: NONE` Saf Performans Paketi + `settings.ini` Düzeltmeleri)

Build v6 üzerine **sıfır shader/pipeline önbellek yeniden derlemesi (`Cache: NONE`)** ile eklenen saf performans yükseltmeleri *(Build v7 canlı A/B FPS/stutter farkı ayrıca ölçülecektir)*:
- **Sertleştirilmiş `#3945` GPU Kuyruk, Bariyer & Kart Shader Paketi (`queue.rs`, `host.rs`, `barriers.rs`, `indirect.rs`, `list.rs`, `sparse.rs`, `readbacks.rs`, `dlssfg.rs`, `mvfg.*`):**
  - Hazır kuyruk koşularını birleştirir (`Held::Value` sıralama korumasıyla sertleştirilmiş), yeni dokularda gereksiz kuyruk-arası beklemeleri atlar, küresel NULL UAV bariyerleri yerine hedefli `D3D12_BARRIER_TYPE_BUFFER` / `uav_barrier_for` kullanır, `CARD_COMPARE_WIDE`/`CARD_FETCH` kart shader'larını `uint4` vektörleştirir ve DLSS-FG bariyerlerini toplulaştırır.
- **256-bit AVX2 SIMD BCPack Sıkıştırma Açma (`#1881`):**
  - Ryzen 5 3600 Zen 2 tam genişlikli 256-bit AVX2 ile `larp-formats/src/bcpack.rs` rANS sıkıştırma açmayı hızlandırır (Build v3 `#3906` 16 MiB TLS scratch havuzu korunarak, sıfır yeni crate).
- **5'li CPU Çizim Kaydı & Bellek Hızlı Yol Paketi (`#1229`, `#1733`, `#1209`, `#4083`, `#2131`):**
  - `#1229`: Kilitsiz `mirror_sampler_fast`, 64-girişli TLS seqlock `REFRESH_CACHE`, `kept_pipelines` tekilleştirme, tekil 32B descriptor çözümü ve `root_srv`'de COM `GetGPUVirtualAddress()` atlama.
  - `#1733`: 64 `SHARED` placed-view şeridinde okuma-öncelikli `RwLock` + `shadow::KEPT` TLS `4→16`.
  - `#1209`: 64-bit hash `ViewIndex` (tekrarlı `View` kopyalarını kaldırır), `#4083`: kilitsiz bounded TLS `READY_SCRATCH`, `#2131`: `O(expired)` `prune_going` + önbellekli `going_bytes`.
- **Canlı `play.log` Teşhisiyle Bulunan 3 `settings.ini` Düzeltmesi + Görsel Kayıpsız GPU Ayarları:**
  - **`frame_rate = 60`:** `LARP_RESPECT_INI=1` açıkken `settings.ini`'deki eski `30` FPS sınırına düşmeyi engeller.
  - **`texture_level_bias = default` (`-1,5`):** Series S'in yerel keskin `-1,5` mip bias'ını geri kazandırır (önceki `-0,5` dokuları +1 mip bulanıklaştırıyordu — **0 ms** ücretsiz netlik artışı!).
  - **`volumetrics_lighting_quality = low`:** Hem `Quality` hem `Balanced` profilinde Series S varsayılanı korunur (`Balanced`'taki `medium` gerilemesi giderildi).
  - **Görsel kayıpsız ekler (`When::Now`):** `reflex = boost` (P-state saat düşüşünü önler), `lens_flares_screen_res_div_exponent = 2`, `shadow_alpha_tinted_shadows = off`, `map_msaa = off` + `Tuxlarp` Tab 2'de isteğe bağlı `Ağaç/Su Tessellation` hızlı ayarları ve `linux-16gb-tune.sh`'da taşınabilir `vm.max_map_count >= 1048576` kontrolü.

---

## Build v6 Yenilikleri (`Cache: NONE` 8-PR Güç Paketi + `Tuxlarp` v2)

Build v5 üzerine **sıfır shader/pipeline önbellek yeniden derlemesi (`Cache: NONE`)** ile eklenen 8 yeni PR ve `Tuxlarp` v2 *(Build v5/v6 canlı A/B FPS farkı ayrıca ölçülecektir)*:
- **RT & Proton Stabilite Paketi (`#2335`, `#4193`, `#2004`, `#4176` + non-diag bariyer temizliği):**
  - `#2335`: Release derlemelerinde `Ready::counts` (`u252`) sysmem yerine doğrudan `DEFAULT` VRAM'e alınır (TLAS atomik PCIe yükü kalkar) + non-diag `INSTANCES` gereksiz UAV bariyeri atlanır.
  - `#4193`: RT yardımcı shader'ları (`DECODE`/`POSITIONS`/`INSTANCES`/`TRIANGLES`) `StructuredBuffer<uint>` olarak Wine yerleşik `d3dcompiler_47` ile tam uyumlu hale getirildi.
  - `#2004`: Meshlet `ib_bytes`/`vertex_count` sınır kontrolü ve BLAS öncesi `NaN`/`Inf`/`|coord| > 1e10` tepe temizliği (Xid 13 MMU fault ve bozuk devasa BVH AABB koruması).
  - `#4176`: `rt.rs` `RwLock<FastSet>` + `draw.rs` `draw::State::cached_pipeline` sıcak yol kilit/arama iyileştirmesi.
- **CPU Kopya, Pipeline İşçisi & VRAM Mip Paketi (`#3900`, `#4178`, `#3740`, `#3634`):**
  - `#3900`: `bufobj` yüklemelerinde yalnızca kirli (dirty) aralıkları kopyalar (`copy_send` tepe yükünü düşürür).
  - `#4178`: `draw.rs` `heap_buffers` aralık önbelleği + kilitsiz `Shadow::whole_at`.
  - `#3740`: Dünya yüklemesi (`PHASES_DONE`) sonrası arka plan pipeline derleyici işçi sayısını `2` ile sınırlar (6C/12T Ryzen 5 3600'da oyun içi CPU çekişmesini önler).
  - `#3634`: `mips::Store` içinde aynı `(path, index)` dokusunun daha kaba eski mip kopyalarını içerik tabanlı tekilleştirerek `LARP_KEPT_MIPS_MB` VRAM havuzunu temiz tutar.
- **`Tuxlarp` v2 (3-Sekmeli Native Libadwaita Arayüzü):**
  - **`Başlat`:** Runtime Sürümü seçicisi (`v1.3.0-rc.1 Build v6` ↔ `v1.2.6-rc.2 Build v3 Eski Yedek`), DLSS Modu, tek tıkla kurulum ve canlı sağlık durumu.
  - **`Ayarlar`:** Uygulama içi güvenli **`settings.ini` Hızlı Ayarları** (`Frame Generation`, `NVIDIA Reflex`, `NIS Sharpening`, `Texture Level Bias`, `Motion Blur` — otomatik yedekli, oyun çalışırken kilitli) + **NVIDIA Ampere GPU Fast-Path (`HOST_FLOAT` + `NATIVE16`)** anahtarı + yol/sistem araçları.
  - **`Ölçüm & Önbellek`:** İki logu saf oynanış metrikleriyle karşılaştıran **A/B Benchmark Karşılaştırma** tablosu (`analyze-run.py --json`) + `~/.cache/larp/` ve `blobs-*` boyutlarını gösteren **%100 salt-okunur Güvenli Önbellek İnceleyici** (silme düğmesi yoktur).

---

## Ölçülen Gerçek Sonuçlar (Aynı Bilgisayarda)

**Test sistemi:** CachyOS Linux `7.3.6`, NVIDIA open kernel `620.73.04`, RTX 3060 12 GB (ReBAR 16 GiB BAR1), Ryzen 5 3600, 16 GB DDR4 + zram, NVMe, `1920×1080`, `DLSS FG 2×` (Streamline `2.14.16` + MFG Unlocker `1.7.3`), `texture_detail = full`.

| Metrik *(Saf oynanış, `>=4000 draw/kare`, menü/FG geçişleri hariç)* | Resmî RC.2 Başlangıç (`GE-Proton 11-14`, ReBAR Kapalı, **DLSS Perf `544p`**) | **Build v3** (`v1.2.6-rc.2`, ReBAR Açık, **DLSS Quality `720p`**) | **Build v4** (`v1.3.0-rc.1`, `#3951` 4× arşiv, **DLSS `Balanced`**) | **Build v7 Canlı** (`v1.3.0-rc.1`, `#3945`+`#1881`+60FPS/`-1.5`, **DLSS Perf `544p` + FG 2×**) |
|---|---:|---:|---:|---:|
| Ölçülen saf oynanış penceresi | 11 pencere | 82 pencere (~7 dk) | 21 pencere | Canlı sürüş gözlemi |
| **Temel FPS** *(FG hariç, F9)* | `16,3 fps` | `15,9 fps` *(~32 FG 2×)* | `17,8 fps` *(~35,6 FG 2×)* | **`23–28 fps`** *(**`46–56` FG 2×**)* |
| **`>250 ms` donma (saf oynanış)** | `1/11 (%9,1)` | **`0/82 (%0,0)`** | **`0/21 (%0,0)`** | — |
| **`>100 ms` pencere oranı** | `%36,4` | `%20,7` | **`0/21 (%0,0)`** | — |
| **En uzun kare (saf oynanış)** | `381,7 ms` | `146,5 ms` | **`96,9 ms`** | — |
| **CPU `preparing` / `copies`** | `9,2 ms / 20,9 ms` | `6,3 ms / 15,2 ms` | `6,3 ms` | **`copies 0,1 ms / 0,2 MB`** |
| **Tepe VRAM / Hata** | `0` *(11-14 Xid 109)* | `0` / 0 çökme | `8669 MB` / 0 çökme | **`7477 MB`** / 0 çökme |

> **Dürüst not:** Yukarıdaki sayılar aynı sistemde alınan gerçek açık-dünya sürüş kayıtlarının (`rtx3060-linux/analyze-run.py` + canlı `play.log`) çıktısıdır. Build v8 GPU Fast-Path (`HOST_FLOAT=1` + `NATIVE16=1`) değerleri tek seferlik önbellek ısınmasından sonra `Tuxlarp` → **Ölçüm & Önbellek** sekmesinden A/B olarak kıyaslanabilir.

---

## Hızlı Başlangıç — `Tuxlarp` v2 (3-Sekmeli GTK4 / Libadwaita Arayüzü)

```bash
# Gerekli GTK4 + Libadwaita paketleri:
# Arch / CachyOS: sudo pacman -S python-gobject gtk4 libadwaita
# Fedora:         sudo dnf install python3-gobject gtk4 libadwaita

./rtx3060-linux/tuxlarp
```

Uygulama menüsüne (KDE / GNOME) kısayol eklemek için:
```bash
./rtx3060-linux/install-desktop.sh
```

**`Tuxlarp` v2 neler yapar?**
- **`Başlat` sekmesi:** `v1.3.0-rc.1 Build v6` ↔ `v1.2.6-rc.2 Build v3` runtime seçici, DLSS Quality/Balanced/Performance, tek tıkla SHA-256 doğrulamalı otomatik kurulum/atomik yerleştirme ve canlı sistem sağlığı.
- **`Ayarlar` sekmesi:** Oyun dışındayken güvenli `settings.ini` hızlı ayarları (`Frame Generation`, `Reflex`, `NIS Sharpening`, `Texture Level Bias`, `Motion Blur`), **NVIDIA Ampere GPU Fast-Path (`HOST_FLOAT` + `NATIVE16`)** anahtarı, 16 GB çekirdek ayarı (`pkexec`) ve dosya yolları.
- **`Ölçüm & Önbellek` sekmesi:** `work/ab-runs/*.log` + `play.log` için görsel A/B saf-oynanış fark tablosu + `~/.cache/larp/` ve `blobs-*` boyutlarını gösteren salt-okunur önbellek inceleyici.

---

## Sıfırdan Kurulum — Adım Adım Yapılması Gerekenler

Aşağıdaki 6 adımı sırayla uygulayın. Hiçbir adım kayıt dosyalarınıza veya oyun dosyalarınıza zarar vermez.

### Adım 1 — BIOS'ta Resizable BAR (ReBAR) Açın *(Zorunlu)*

ReBAR kapalıyken RTX 3060'ın CPU'nun görebildiği VRAM penceresi (BAR1) yalnızca `256 MiB` ile sınırlıdır; bu da `GPU_UPLOAD` yolunu kapatıp PCIe kopya darboğazına yol açar.

1. Bilgisayarı yeniden başlatıp **BIOS**'a girin.
2. **Above 4G Decoding** → `Enabled`
3. **Re-Size BAR Support** → `Auto` / `Enabled`
4. **CSM (Compatibility Support Module)** → `Disabled` *(ReBAR için genelde gerekir)*
5. Kaydedip Linux'a dönün ve doğrulayın:
   ```bash
   nvidia-smi -q | grep -A3 "BAR1 Memory Usage"
   ```
   `Total : 16384 MiB` görüyorsanız ReBAR hazırdır.

---

### Adım 2 — `GE-Proton11-17` (veya üstü) Kurun

`GE-Proton11-14`'teki eski `vkd3d-proton` sürümü NVIDIA'da `dxil-spirv` kaynaklı **`Xid 109 CTX SWITCH TIMEOUT`** çökmelerine yol açar. **`GE-Proton11-17-x86_64`** bu hatayı çözer ve `PROTON_NVIDIA_NVCUDA=1` desteğini korur.

- **ProtonUp-Qt** üzerinden veya GitHub Releases'tan `GE-Proton11-17` indirip şu dizine açın:
  ```text
  ~/.local/share/Steam/compatibilitytools.d/GE-Proton11-17-x86_64
  ```
- Sürücü: NVIDIA open kernel **620.x** (test edilen: `620.73.04`) ve `/dev/ntsync` destekli güncel Linux çekirdeği (CachyOS / Arch önerilir).

---

### Adım 3 — 16 GB RAM & NVMe İçin Linux Çekirdek Ayarı *(Her Yeniden Başlatmada İsteğe Bağlı)*

16 GB DDR4 + zram sistemlerde `THP=always` bellek parçalanmasına ve NVIDIA sürücüsünde `NV_ERR_NO_MEMORY` hatalarına yol açabilir. Kalıcı değişiklik yapmayan geçici script'i çalıştırın:

```bash
sudo bash rtx3060-linux/linux-16gb-tune.sh
```
*(Ne yapar: `vm.swappiness=60`, `vm.vfs_cache_pressure=125`, `vm.page-cluster=0`, `THP=madvise`, NVMe scheduler=`none`. Yeniden başlatınca varsayılana döner.)*

---

### Adım 4 — Özel `larp.exe` ve Güncellenmiş Shader'ları Derleyin

#### Gerekli araçları kurun

**Arch / CachyOS:**
```bash
sudo pacman -S clang lld llvm cargo-xwin directx-shader-compiler rustup
```
**Fedora:**
```bash
sudo dnf install clang lld llvm cargo-xwin directx-shader-compiler rustup
```

#### Derleyin ve yerleştirin

```bash
git clone https://git.cukdev.com/emir/larp-3060linux.git
cd larp-3060linux
bash linux/build.sh --install-toolchain
```

Derleme bittiğinde `target/x86_64-pc-windows-msvc/release/larp.exe` ve `target/shader-replace/` oluşur. Resmî **LARP `v1.3.0-linux-rc.1` Linux FULL paketini** ayrı bir çalışma klasörüne açıp (`bin/dlss`, `bin/streamline`, `bin/mfg` dahil), derlediğiniz `larp.exe`, `target/shader-replace/` ve `linux/run.sh` dosyalarını kopyalayın:

```bash
# Örnek: LARP_RUNTIME_DIR=/yol/larp-v130-runtime
cp -f target/x86_64-pc-windows-msvc/release/larp.exe "$LARP_RUNTIME_DIR/bin/larp.exe"
cp -a target/shader-replace/. "$LARP_RUNTIME_DIR/bin/shader-replace/"
cp -f linux/run.sh "$LARP_RUNTIME_DIR/linux/run.sh"
```

---

### Adım 5 — `settings.ini` Görsel + Performans Profilini Uygulayın

```bash
python3 rtx3060-linux/apply-rtx3060-quality-settings.py --profile quality
```
- **Netlik artırıcılar:** `upscaler_mode = quality` (`1280×720`), `upscaler_sharpening = off` *(-0,27 ms, kalibresiz HDR haleleri yok)*, `texture_detail = full`, `texture_level_bias = default` *(Series S'in yerel keskin `-1,5` mip bias'ı)*.
- **Görsel kayıpsız GPU tasarrufları:** `pom_quality = low`, `shadow_particle_shadows = off`, `shadow_alpha_tinted_shadows = off`, `lens_flares_screen_res_div_exponent = 2`, `map_msaa = off`, `rt_lod_light_shadows = off`, `ssro_sample_count = 2`, `volumetrics_lighting_quality = low`, `water_reflection_res_x = 512`, `water_reflection_res_y = 256`.
- **Korunanlar:** `1920x1080`, `frame_rate = 60`, `upscaler = dlss`, `frame_generation = 2x`, `reflex = boost`, `motion_blur = off`, araç yoğunluğu ve F10 kontrolü (`LARP_RESPECT_INI=1`).

---

### Adım 6 — Oyunu Başlatın

```bash
# DLSS Quality (1280x720 -> 1920x1080) — önerilen
LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
  ./rtx3060-linux/launch-quality.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
```

İsteğe bağlı A/B testi olarak **NVIDIA Ampere GPU Fast-Path** (`LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1`, ayrı ~7,5 GB önbellek ısınmalı):
```bash
LARP_HOST_FLOAT=1 LARP_SHADER_NATIVE16=1 LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
  ./rtx3060-linux/launch-quality.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
```

---

## Önemli Kullanım Notları

1. **Build v6 `Cache: NONE`:** Build v5'ten Build v6'ya geçişte yeni shader/pipeline önbellek derlemesi **gerekmez**! Yalnızca ilk kez v1.3.0'a geçerken veya isteğe bağlı `GPU Fast-Path` (`LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1`) açıldığında ayrı önbellek anahtarıyla tek seferlik ısınma (~25–35 dk) yapılır.
2. **Oyun İçinde F10'dan Canlı DLSS Modu Değiştirmeyin (`#3064`):** Modu her zaman başlatmadan önce `Tuxlarp`, `launch-quality.sh` / `launch-balanced.sh` veya `apply-rtx3060-quality-settings.py` ile seçin.
3. **Kendi Oturumunuzu Ölçün:** `Tuxlarp` → **Ölçüm & Önbellek** sekmesi veya:
   ```bash
   python3 rtx3060-linux/analyze-run.py ~/.local/share/larp/play.log
   ```

---

## Bu Fork'taki Tüm Teknik Değişiklikler

### 1. Görsel Doğruluk, Kamera & NVIDIA Linux Düzeltmeleri
- **Güneş & yerel ışık kareli gölge çözümü (`#3121` + `#2941` + `#3096` + `#3958`)**
- **Islak yüzey kırmızı/pembe parıltı düzeltmesi (`#3249`)** + **Küp yansıma & OOB view kelepçesi (`#2180`)** + **SSR 4×4 kare, ters-bölüm & ScreenProbes/Quad düzeltmeleri (`#4059`, `#3251`, `#521` güvenli alt küme, `#2096`, `#2101`)**
- **Native First-Person (`#4181`):** Yerel görüş modu döngüsü, araç içi baş-kemiği kamerası ve Pause menüsünde 19 yeni kamera ayarı.

### 2. CPU Stutter, Çizim Kaydı, Kopya, Bellek & Kuyruk Optimizasyonları
- **Build v6 `Cache: NONE` CPU/Kopya/Mip Paketi (`#3900`, `#4178`, `#4176`, `#3740`, `#3634`):** Kirli-aralık `bufobj` kopyaları, `heap_buffers` aralık önbelleği + kilitsiz `Shadow::whole_at`, `draw::State::cached_pipeline`, oyun içi arka plan derleyici işçi sınırı (`2`), içerik tabanlı kaba mip tekilleştirme.
- **CPU Draw-Recording Paketi (`#4219`, `#4212`, `#4230`, `#4237`, `#4234`)** + **Wine VRAM & Tam Ekran (`#4196`, `#4195`)** + **`v1.3.0` `#3951` 4× paralel arşiv okuma**.
- **`staging.rs` + `heapfeed.rs` + `host.rs` (`0ba5c2a`, `5bc5b1b`)**, **off-thread doku/mip hattı (`#3092` + 3 işçili detile havuzu)**, **ReBAR `GPU_UPLOAD` staging (`#4042`)**, **kuyruk örtüştürme & frame pacing (`#2253`, `#3986`, `#3987`, `#3906` seçici)**.

### 3. Ampere SM 8.6 GPU, Shader & RT/BVH Optimizasyonları
- **Build v6 `Cache: NONE` RT Paketi (`#2335`, `#4193`, `#2004`, `#4176` `rt.rs` + non-diag bariyer temizliği):** `rt_counts` DEFAULT VRAM, Wine `d3dcompiler_47` `StructuredBuffer<uint>` RT yardımcıları, meshlet sınır kontrolü + NaN/Inf tepe temizliği, `RwLock<FastSet>` RT yürüyüşü.
- **Wave32 bariyer & bitcode optimizasyonları (`#772`, `#3908`, `#3482`, `bf3abce`)** + **İsteğe bağlı NVIDIA Ampere GPU Fast-Path (`#484`/`#3354` `LARP_HOST_FLOAT=1` + `#3670` `LARP_SHADER_NATIVE16=1`)** + **RT & BVH (`#3813`, `#995`, `#1444`, `#3497`, `#4021`, `#3513`)**.

---

## Depo Yapısı (`rtx3060-linux/`)

| Dosya | Açıklama |
|---|---|
| [`rtx3060-linux/tuxlarp`](rtx3060-linux/tuxlarp) / [`tuxlarp.py`](rtx3060-linux/tuxlarp.py) | **Tuxlarp v2** — 3-sekmeli GTK4 + Libadwaita başlatıcı (`Başlat`, `Ayarlar` hızlı `settings.ini` + GPU Fast-Path, `Ölçüm & Önbellek` A/B karşılaştırma + salt-okunur önbellek inceleyici) |
| [`rtx3060-linux/install-desktop.sh`](rtx3060-linux/install-desktop.sh) | Tuxlarp için uygulama menüsü (`.desktop`) kısayolu kurucusu |
| [`rtx3060-linux/profile-rtx3060-16gb.env`](rtx3060-linux/profile-rtx3060-16gb.env) | Doğrulanmış tüm `LARP_*` / `VKD3D_CONFIG` ortam değişkenleri (`LARP_RESPECT_INI=1` dahil) |
| [`rtx3060-linux/launch-quality.sh`](rtx3060-linux/launch-quality.sh) | Terminalden tek komutluk **DLSS Quality (`1280×720`)** başlatıcı + otomatik oturum analizi |
| [`rtx3060-linux/launch-balanced.sh`](rtx3060-linux/launch-balanced.sh) | Terminalden tek komutluk **DLSS Balanced (`1120×624`)** başlatıcı |
| [`rtx3060-linux/apply-rtx3060-quality-settings.py`](rtx3060-linux/apply-rtx3060-quality-settings.py) | Yedekli `settings.ini` profil & hızlı ayar (`--set KEY=VALUE`) aracı |
| [`rtx3060-linux/linux-16gb-tune.sh`](rtx3060-linux/linux-16gb-tune.sh) | 16 GB RAM + zram + THP + NVMe geçici Linux çekirdek ayarı |
| [`rtx3060-linux/analyze-run.py`](rtx3060-linux/analyze-run.py) | Saf oynanış / `p99` / `>100 ms` / `LARP_PREP_PROFILE` log analiz, A/B ve `--json` aracı |
