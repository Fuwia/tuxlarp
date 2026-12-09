# LARP — RTX 3060 12 GB + Ryzen 5 3600 + 16 GB RAM (Linux) Optimize Sürümü

Bu depo, resmî [larpcity/larp](https://github.com/larpcity/larp) **`v1.3.0-linux-rc.1`** (`fcd3dfe`) sürümünün; **Linux + NVIDIA RTX 3060 12 GB (Ampere SM 8.6) + Ryzen 5 3600 (6C/12T) + 16 GB DDR4 RAM** donanımında **GTA VI (Xbox Series S profili)** için baştan sona optimize edilmiş özel fork'udur (Build v4: `v1.3.0-linux-rc.1` tabanı + Build v3 RTX 3060 Linux yamaları + `Tuxlarp`).

Ana hedefler:
1. **Sürüş stutter'ını kesmek** (CPU `preparing` sıçramalarını, `>250 ms` donmaları, arşiv okuma darboğazlarını ve 16 GB RAM/zram baskısını ortadan kaldırmak).
2. **Linux + NVIDIA görsel bozulmalarını düzeltmek** (güneş/yerel ışık kareli gölgeleri, küp yansıma kırmızı parıltıları, araç boyası 4×4 SSR kareleri, kalibresiz HDR sharpening haleleri).
3. **DLSS Performance (`960×544`) yerine DLSS Quality (`1280×720 → 1920×1080`)** ile görüntüyü belirgin biçimde netleştirip akıcı oynanışı ve **araç yoğunluğunu hiç düşürmeden** korumak.

> Resmî upstream `v1.3.0-linux-rc.1` belgesi için: [`README.upstream.md`](README.upstream.md)

---

## `v1.3.0-linux-rc.1` Taban Yenilikleri (Build v4)

Build v3'teki tüm RTX 3060 Linux yamalarına ek olarak upstream `v1.3.0-linux-rc.1` birleştirmesi şu yenilikleri getirir *(Build v4 için canlı A/B FPS/stutter ölçümleri henüz alınmamıştır; aşağıdaki tablo Build v3 ölçüm tabanıdır)*:
- **4× daha hızlı arşiv okuma (`#3951`):** `dstorage` iş parçacıklarının her birine ayrı dosya tanıtıcısı (file handle) vererek dosya kilidi çekişmesini kaldırır (`#3906` 16 MiB TLS scratch havuzuyla birlikte çalışır).
- **Kapsamlı/izole shader önbelleği (`#3099`, `#3683`, `#3875`, `#3755`):** Paket sürümü ve test kodları shader çevirici anahtarından ayrıldı; böylece yeni sürümlerde gereksiz tam önbellek sıfırlaması azalır ve `LARP_HOST_FLOAT` gibi opt-in bayraklar ayrı önbellek anahtarlarında izole saklanır.
- **İsteğe bağlı NVIDIA float hızlandırması (`LARP_HOST_FLOAT=1`, `#484` / `#3354`):** Varsayılan olarak **`0` (kapalı)** gelir; NVIDIA Ampere'de yerel `FMax`/`FMin`, `med3` clamp ve sabitli `legacy_mul` kısayollarını A/B testiyle denemenizi sağlar *(ayrı önbellek anahtarı kullandığı için ilk açılışta tek seferlik ısınma gerektirir)*.

---

## Ölçülen Gerçek Sonuçlar (Aynı Bilgisayarda — Build v3 Tabanı)

**Test sistemi:** CachyOS Linux `7.3.6`, NVIDIA open kernel `620.73.04`, RTX 3060 12 GB (ReBAR 16 GiB BAR1), Ryzen 5 3600, 16 GB DDR4 + zram, NVMe, `1920×1080`, `DLSS FG 2×` (Streamline `2.14.16` + MFG Unlocker `1.7.3`), `texture_detail = full`.

| Metrik *(Saf oynanış, `>=4000 draw/kare`, menü/FG geçişleri hariç)* | Resmî RC.2 Başlangıç (`GE-Proton 11-14`, ReBAR Kapalı, **DLSS Perf `544p`**) | **Bu Fork — Build v3** (`GE-Proton 11-17`, ReBAR Açık, **DLSS Quality `720p`**) | Fark |
|---|---:|---:|---|
| İç render çözünürlüğü | `960×544` (522K piksel) | **`1280×720` (922K piksel)** | **+%76,5 daha fazla piksel** |
| Ölçülen saf oynanış penceresi | 11 pencere | **82 pencere (~7 dk sürüş)** | — |
| **Temel FPS** *(FG hariç, F9)* | `16,3 fps` | **`15,9 fps`** *(~32 FG 2×; `544p`'de `20,0 fps`)* | Neredeyse aynı FPS'te **720p Quality!** |
| **`>250 ms` donma (saf oynanış)** | `1/11 (%9,1)` | **`0/82 (%0,0)`** | **Sıfır büyük takılma** |
| **En uzun kare (saf oynanış)** | `381,7 ms` | **`146,5 ms`** | **2,6× daha düşük tepe** |
| **`>100 ms` pencere oranı** | `%36,4` | **`%20,7`** | Neredeyse yarı yarıya |
| **CPU `preparing` (ortanca / tepe)** | `9,2 ms / 20,9 ms` | **`6,3 ms / 15,2 ms`** | **-%31,5 CPU hazırlık** |
| **Shared GPU RAM** | `930 MB` | **`552 MB`** | **-378 MB** (ReBAR) |
| **`ERROR larp_gpu::regions` / çökme** | `0` *(11-14'te Xid 109 riski)* | **`0` / 0 çökme** | Tamamen stabil |

> **Dürüst not:** Yukarıdaki sayılar kontrollü sabit-rota sentetik benchmark değil, aynı sistemde alınan gerçek açık-dünya sürüş loglarının (`rtx3060-linux/analyze-run.py`) çıktısıdır. `DLSS Quality` yerine `DLSS Balanced (1120×624)` seçilirse temel FPS daha da yükselir. `v1.3.0-linux-rc.1` (Build v4) ve isteğe bağlı `LARP_HOST_FLOAT=1` kazanımları canlı A/B koşularıyla ayrıca ölçülecektir.

---

## Hızlı Başlangıç — `Tuxlarp` (GTK4 / Libadwaita Arayüzü)

Terminal ile uğraşmadan **DLSS Quality / Balanced / Performance** seçip başlatmak, resmî DLL'leri (**DLSS / Streamline / MFG**) + `settings.ini` profilini tek tıkla kurmak ve sistem durumunu (ReBAR, GE-Proton11-17, DLL'ler) görmek için yerleşik **`Tuxlarp`** başlatıcısını kullanabilirsiniz:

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

**`Tuxlarp` neler yapar?**
- **Tek tıkla mod seçimi:** `DLSS Quality (1280×720)`, `DLSS Balanced (1120×624)` veya `DLSS Performance (960×544)` — başlatmadan önce yalnızca `upscaler_mode` güncellenir, F10 menüsü kilitlenmez.
- **Tek tıkla Otomatik Kur / Onar:** Eksikse resmî Linux FULL paketini doğrulamalı indirip **DLSS (`nvngx_dlss.dll`), Streamline (`sl.interposer.dll`) ve MFG Unlocker (`winmm.dll`)** DLL'lerini yerleştirir, yerel derlenmiş `larp.exe` + güncellenmiş gölge/RT DXIL'lerini üzerine koyar ve `settings.ini` profilini yedek alarak uygular.
- **Canlı sistem kontrolü & oturum analizi:** ReBAR (BAR1), `GE-Proton11-17`, DLL ve `settings.ini` durumunu gösterir; tek tıkla 16 GB RAM/zram/NVMe çekirdek ayarını (`pkexec`) uygular ve oyun kapanınca `analyze-run.py` özetini pencere içinde basar.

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

Derleme bittiğinde:
- `target/x86_64-pc-windows-msvc/release/larp.exe`
- `target/shader-replace/` (derlenmiş DXIL replacement shader'ları)

oluşacaktır. Resmî **LARP `v1.3.0-linux-rc.1` (veya `v1.2.6-linux-rc.2`) Linux paketini** ayrı bir çalışma klasörüne açıp (`bin/dlss`, `bin/streamline`, `bin/mfg` dahil), derlediğiniz `larp.exe` ve `target/shader-replace/` içeriğini o klasördeki `bin/` içine kopyalayın:

```bash
# Örnek: LARP_RUNTIME_DIR=/yol/larp-v130-runtime
cp -f target/x86_64-pc-windows-msvc/release/larp.exe "$LARP_RUNTIME_DIR/bin/larp.exe"
cp -a target/shader-replace/. "$LARP_RUNTIME_DIR/bin/shader-replace/"
```

> **İpucu:** DLSS 4.5 (`nvngx_dlss.dll 310.9+`), Streamline (`sl.interposer.dll 2.14.16`) ve RTX 3060'ta DLSS FG 2× için MFG Unlocker (`1.7.3`) resmî Linux paketindeki `bin/dlss`, `bin/streamline` ve `bin/mfg` klasörlerinden gelir.

---

### Adım 5 — `settings.ini` Görsel + Performans Profilini Uygulayın

Bu adım mevcut `~/.local/share/larp/data/7952987A/settings.ini` dosyanızı otomatik olarak **`settings.ini.bak-before-quality`** adıyla yedekler ve F10 menüsünü kilitlemeden **DLSS Quality (`1280×720`)** profilini yazar:

```bash
python3 rtx3060-linux/apply-rtx3060-quality-settings.py --profile quality
```

**Ne değiştirir?**
- **Netlik artırıcılar:** `upscaler_mode = quality` (`1280×720`), `upscaler_sharpening = off` *(kalibresiz linear-HDR NIS halelerini kaldırır ve `-0,27 ms` kazandırır)*, `texture_detail = full`, `texture_level_bias = -0.5`.
- **Görsel kayıpsız / çok düşük etkili GPU tasarrufları:** `rt_lod_light_shadows = off`, `shadow_particle_shadows = off`, `pom_quality = low`, `ssro_sample_count = 2`, `volumetrics_lighting_quality = low`, `water_reflection_res_x = 512`, `water_reflection_res_y = 256`.
- **Korunanlar:** `1920x1080`, `upscaler = dlss`, `frame_generation = 2x`, `reflex = on`, `motion_blur = off`, araç yoğunluğu ve F10 kontrolü.

> **Alternatifler:**
> - Daha yüksek FPS için Balanced (`1120×624`): `--profile balanced`
> - Eski ayarlarınıza tek komutla dönmek için: `--profile restore`

---

### Adım 6 — Oyunu Başlatın

```bash
# DLSS Quality (1280x720 -> 1920x1080) — önerilen
LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
  ./rtx3060-linux/launch-quality.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
```

İsteğe bağlı A/B testi olarak **`LARP_HOST_FLOAT=1`** (NVIDIA yerel float hızlandırması, ayrı önbellek ısınmalı) denemek için:
```bash
LARP_HOST_FLOAT=1 LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
  ./rtx3060-linux/launch-quality.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
```

Yoğun trafikte ekstra FPS payı isterseniz **Balanced (`1120×624`)** başlatıcısı:
```bash
LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
  ./rtx3060-linux/launch-balanced.sh "/yol/Grand Theft Auto VI/game/game_scarlett_master.exe"
```

---

## Önemli Kullanım Notları

1. **İlk Açılışta Tek Seferlik Önbellek Isınması:**
   - Bu derleme yeni shader çevirisi (`#2180`, `#772`, `LARP_LOOP_EXIT=1`, `LARP_JOIN_EDGES=1` ve `v1.3.0` kapsamlı önbellek anahtarı) içerdiği için **yalnızca ilk açılışta ~25–35 dakika** pipeline derlemesi yapılır (ilk ~2.000 ağır RT/compute shader yavaş görünür, kalan ~89.000 grafik pipeline hızla akar).
   - **İkinci açılıştan itibaren ~30 saniyede** doğrudan oyuna girersiniz.
   - `LARP_HOST_FLOAT=1` etkinleştirilirse `=0` önbelleğini bozmadan ayrı bir önbellek anahtarıyla tek seferlik ısınma yapar; `=0`'a dönmek anlıktır.
   - Diskinizde en az **15–20 GB boş yer** bulundurun (her aktif `GE-Proton11-17` önbellek kümesi `~7,5 GB` yer kaplar; eski Proton sürümlerinin `~/.cache/larp/pipelines/blobs-*` klasörlerini silebilirsiniz).
2. **Oyun İçinde F10'dan Canlı DLSS Modu Değiştirmeyin (`#3064`):**
   - Oynarken canlı olarak `upscaler_mode` değiştirmek renderer sıfırlaması sırasında `larp_gpu::regions` hatalarına ve 2 saniyelik donmalara yol açabilir. Modu her zaman oyunu açmadan önce başlatıcı veya `apply-rtx3060-quality-settings.py` ile seçin.
3. **Kendi Oturumunuzu Ölçün:**
   - Oyundan çıktığınızda başlatıcı otomatik analiz basar; elle çalıştırmak için:
     ```bash
     python3 rtx3060-linux/analyze-run.py ~/.local/share/larp/play.log
     ```
   - Menü karelerini ayırır, saf oynanış temel FPS'ini (FG hariç), `p99`, `>100 ms` / `>250 ms` pencerelerini ve `LARP_PREP_PROFILE` CPU kırılımını gösterir.

---

## Bu Fork'taki Tüm Teknik Değişiklikler

### 1. Görsel Doğruluk & NVIDIA Linux Düzeltmeleri
- **Güneş & yerel ışık kareli gölge çözümü (`#3121` + `#2941` + `#3096` + `#3958`):** NVIDIA 32-lane tiled-shadow çevirisi (`CS_ShadowRenderTiled*`, `CS_RTConstantCostShadowsTileClassificationNormalCones`), `191ecaed66eea3b1` (`RWBuffer<uint>` + atomik `InterlockedOr`), `R8_UINT` 6+2 yerel ışık atlası bit yerleşimi ve `WaveActiveBallot` denoise kaydı düzeltmesi.
- **Küp yansıma & OOB view kelepçesi (`#2180`):** Linux/Proton'da küp yansımaları LOD 0'a sabitlenir, taşan mip/slice view'lar kelepçelenir (araç boyası kırmızı parıltı/kareler ve Xid 13 MMU fault koruması).
- **SSR 4×4 kare, SSR ters-bölüm & ScreenProbes/Quad düzeltmeleri (`#4059`, `#3251`, `#521` güvenli alt küme, `#2096`, `#2101`):** Araç boyası/cam 4×4 SSR kareleri, erken çıkış bariyerleri ve `QuadReadLaneAt` NaN parıltıları giderildi.

### 2. CPU Stutter, Bellek & Kuyruk Optimizasyonları
- **`v1.3.0` `#3951` 4× paralel arşiv okuma:** Her `dstorage` iş parçacığı kendi dosya tanıtıcısını kullanır (`#3906` 16 MiB TLS scratch havuzuyla birleştirildi).
- **`staging.rs` + `heapfeed.rs` + `host.rs` (`0ba5c2a`, `5bc5b1b`):** Kare başına ~27.600 COM `AddRef`/`Release` kaldırıldı (`PieceBuffer` / `SendBatch`), bitişik 16B hizasız birleştirme (`extend_current`), discrete GPU'da gereksiz inline-copy taraması atlandı, `LARP_PREP_PROFILE=1` alt-aşama telemetrisi eklendi.
- **Off-thread doku & mip hattı (`#3092` + 3 iş parçacıklı `larp-textures` detile havuzu):** Sürüşte `tex_send` sıçramalarının ana kaynağı olan senkron doku yaratımı ve CPU detile işi submit thread'inden çıkarıldı (`tex_send` tepesi `18,6 ms → 3,8–7,9 ms`).
- **ReBAR `GPU_UPLOAD` staging (`#4042`):** Staging arenaları doğrudan BAR1 VRAM'de tutulur (~300+ MB sistem RAM ve PCIe trafiği tasarrufu).
- **Kuyruk örtüştürme & frame pacing (`#2253`, `#3986`, `#3987`, `#3906` seçici):** Copy kuyruğu `texture_send` öncesinde başlatılır, kilitsiz `Host::sweep()`, 1/4-sayfa artımlı descriptor süpürme, lock-free `LOOSE_LEN`, 16 MiB parçalı shadow bırakma, `dstorage`/`bcpack` 16 MiB TLS scratch yeniden kullanımı, 3-slot overlay ring ve yüksek çözünürlüklü `frame::wait` zamanlayıcısı.

### 3. Ampere SM 8.6 GPU, Shader & RT/BVH Optimizasyonları
- **Wave32 bariyer & bitcode optimizasyonları (`#772`, `#3908`, `#3482`, `bf3abce`):** `LARP_W32_BARRIER_OPT=1` (`split_lds` bariyerlerinde ~%39,5 azalma), tek-lane `wave_base` + blok-0 prolog düzeltmesi (19.073 gerçek GTA VI shader'ında **0 panic** doğrulandı), i64→i32 bölme, `LARP_LOOP_EXIT=1` + `LARP_JOIN_EDGES=1` ile register/occupancy iyileştirmesi.
- **Kapsamlı shader önbelleği & isteğe bağlı NVIDIA float hızlandırması (`#3099`, `#3755`, `#484` / `#3354`):** `LARP_HOST_FLOAT=1` (varsayılan kapalı, opt-in A/B) NVIDIA Ampere için yerel `FMax`/`FMin`, `med3` clamp ve sabitli `legacy_mul` hızlı yollarını izole önbellek anahtarıyla sunar.
- **RT & BVH (`#3813`, `#995`, `#1444`, `#3497`, `#4021`, `#3513`):** 25 RT shader'da `RAY_FLAG_FORCE_OPAQUE` (`DEVICE_HUNG` önleme + daha hızlı RT taraması), release'te `rt_count()` atomik kaldırma, ReBAR VRAM-slab BLAS tablosu, zero-copy CoW BLAS paylaşımı ve NVIDIA+Wine'da `ALLOW_UPDATE` BLAS compaction Xid 13/109 düzeltmesi.

---

## Depo Yapısı (`rtx3060-linux/`)

| Dosya | Açıklama |
|---|---|
| [`rtx3060-linux/tuxlarp`](rtx3060-linux/tuxlarp) / [`tuxlarp.py`](rtx3060-linux/tuxlarp.py) | **Tuxlarp** GTK4 + Libadwaita grafik başlatıcı, tek tıkla DLL/config kurulumu ve canlı sistem kontrolü |
| [`rtx3060-linux/install-desktop.sh`](rtx3060-linux/install-desktop.sh) | Tuxlarp için uygulama menüsü (`.desktop`) kısayolu kurucusu |
| [`rtx3060-linux/profile-rtx3060-16gb.env`](rtx3060-linux/profile-rtx3060-16gb.env) | Doğrulanmış tüm `LARP_*` / `VKD3D_CONFIG` ortam değişkenleri |
| [`rtx3060-linux/launch-quality.sh`](rtx3060-linux/launch-quality.sh) | Terminalden tek komutluk **DLSS Quality (`1280×720`)** başlatıcı + otomatik oturum analizi |
| [`rtx3060-linux/launch-balanced.sh`](rtx3060-linux/launch-balanced.sh) | Terminalden tek komutluk **DLSS Balanced (`1120×624`)** başlatıcı |
| [`rtx3060-linux/apply-rtx3060-quality-settings.py`](rtx3060-linux/apply-rtx3060-quality-settings.py) | Yedekli `settings.ini` profil aracı (`quality` / `balanced` / `performance` / `restore`) |
| [`rtx3060-linux/linux-16gb-tune.sh`](rtx3060-linux/linux-16gb-tune.sh) | 16 GB RAM + zram + THP + NVMe geçici Linux çekirdek ayarı |
| [`rtx3060-linux/analyze-run.py`](rtx3060-linux/analyze-run.py) | Saf oynanış / `p99` / `>100 ms` / `LARP_PREP_PROFILE` log analiz ve A/B karşılaştırma aracı |
