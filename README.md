# LARP — RTX 3060 12 GB + Ryzen 5 3600 + 16 GB RAM (Linux) Optimize Sürümü

Bu depo, resmî [larpcity/larp](https://github.com/larpcity/larp) **`v1.3.0-linux-rc.1`** (`fcd3dfe`) sürümünün; **Linux + NVIDIA RTX 3060 12 GB (Ampere SM 8.6) + Ryzen 5 3600 (6C/12T) + 16 GB DDR4 RAM** donanımında **GTA VI (Xbox Series S profili)** için baştan sona optimize edilmiş özel fork'udur (**Build v5**: `v1.3.0-linux-rc.1` tabanı + Build v3/v4 RTX 3060 yamaları + 10 yeni upstream PR + `linux/run.sh` F10 düzeltmesi + **`Tuxlarp` v1.3.0**).

> - Eski `v1.2.6-linux-rc.2` (Build v3) yedeği `backup-v1.2.6-rc2` dalında korunur; **`Tuxlarp`** içindeki **Runtime Sürümü** seçicisinden tek tıkla eski sürüme dönebilirsiniz.
> - Resmî upstream `v1.3.0-linux-rc.1` belgesi için: [`README.upstream.md`](README.upstream.md)

Ana hedefler:
1. **Sürüş stutter'ını kesmek** (CPU `preparing` sıçramalarını, `>100 ms` / `>250 ms` donmaları, arşiv okuma darboğazlarını ve 16 GB RAM/zram baskısını ortadan kaldırmak).
2. **Linux + NVIDIA görsel bozulmalarını düzeltmek** (güneş/yerel ışık kareli gölgeleri, ıslak yüzey kırmızı/pembe parıltısı `#3249`, küp yansıma kırmızı parıltıları `#2180`, araç boyası 4×4 SSR kareleri `#4059`, kalibresiz HDR sharpening haleleri).
3. **DLSS Performance (`960×544`) yerine DLSS Quality (`1280×720 → 1920×1080`)** ile görüntüyü belirgin biçimde netleştirip akıcı oynanışı ve **araç yoğunluğunu hiç düşürmeden** korumak.

---

## Build v5 Yenilikleri (`v1.3.0-linux-rc.1` + 10 Upstream PR + Tuxlarp v1.3.0)

Build v4'te canlı ölçülen **`17,8 fps` saf oynanış, `0/21 >100 ms` ve `96,9 ms` en uzun kare** temelinin üzerine Build v5 şu yükseltmeleri ekler *(Build v5'in kendi canlı A/B FPS farkı ayrıca ölçülecektir)*:
- **Görsel & Shader Hızlı Yolu (`#3249`, `#3670`, `#484`/`#3354`):**
  - `#3249`: NVIDIA + Proton'da ıslak yüzey kırmızı/pembe parıltı ve NaN bloklarını düzelten point-sample → texel load.
  - `#3670` (`LARP_SHADER_NATIVE16=1`, varsayılan kapalı) + `#484`/`#3354` (`LARP_HOST_FLOAT=1`, varsayılan kapalı): **`Tuxlarp`** içinden tek anahtarla açılabilen **NVIDIA Ampere GPU Fast-Path** (varsayılan önbelleği silmeden ayrı ~7,5 GB hızlı yol önbelleği oluşturur).
- **CPU Çizim Kaydı & Wine İyileştirmeleri (`#4219`, `#4212`, `#4230`, `#4237`, `#4234`, `#4196`, `#4195`):**
  - 5'li CPU draw-recording mikro-optimizasyon paketi (`draw.rs`, `list.rs`, `rt.rs`, `host.rs`, `pipeline/host.rs`).
  - `#4196` (Wine alias-pool VRAM paylaşım eşiği 16 GiB) + `#4195` (Wine borderless tam ekranda `WS_POPUP` / `WS_VISIBLE` düzeltmesi).
- **Native First-Person (`#4181`):** Yerel görüş modu döngüsü, araç içi sürücü baş-kemiği kamerası ve Pause menüsüne 19 yeni kamera ayarı.
- **`linux/run.sh` F10 & Mod Kilidi Düzeltmesi (`LARP_RESPECT_INI=1`):** `run.sh`'ın `LARP_UPSCALER_SCALE=balanced` / `LARP_FRAME_RATE` vb. değişkenleri zorla kilitlemesi düzeltildi; artık `settings.ini` içindeki `Quality` (`1280×720`) ve F10 menüsü tam olarak serbest çalışır.
- **`Tuxlarp` v1.3.0:** `v1.3.0-linux-rc.1` FULL SHA-256 doğrulamalı otomatik kurulum, **Runtime Sürümü seçicisi** (`v1.3.0-rc.1 Build v5` ↔ `v1.2.6-rc.2 Build v3 Eski Yedek`) ve **NVIDIA Ampere GPU Fast-Path** anahtarı.

---

## Ölçülen Gerçek Sonuçlar (Aynı Bilgisayarda)

**Test sistemi:** CachyOS Linux `7.3.6`, NVIDIA open kernel `620.73.04`, RTX 3060 12 GB (ReBAR 16 GiB BAR1), Ryzen 5 3600, 16 GB DDR4 + zram, NVMe, `1920×1080`, `DLSS FG 2×` (Streamline `2.14.16` + MFG Unlocker `1.7.3`), `texture_detail = full`.

| Metrik *(Saf oynanış, `>=4000 draw/kare`, menü/FG geçişleri hariç)* | Resmî RC.2 Başlangıç (`GE-Proton 11-14`, ReBAR Kapalı, **DLSS Perf `544p`**) | **Build v3** (`v1.2.6-rc.2`, ReBAR Açık, **DLSS Quality `720p`**) | **Build v4** (`v1.3.0-rc.1`, `#3951` 4× arşiv okuma, **DLSS `Balanced`** *(run.sh kilidi nedeniyle)*) |
|---|---:|---:|---:|
| Ölçülen saf oynanış penceresi | 11 pencere | 82 pencere (~7 dk) | **21 pencere** |
| **Temel FPS** *(FG hariç, F9)* | `16,3 fps` | `15,9 fps` *(~32 FG 2×)* | **`17,8 fps`** *(~35,6 FG 2×)* |
| **`>250 ms` donma (saf oynanış)** | `1/11 (%9,1)` | **`0/82 (%0,0)`** | **`0/21 (%0,0)`** |
| **`>100 ms` pencere oranı** | `%36,4` | `%20,7` | **`0/21 (%0,0)`** |
| **En uzun kare (saf oynanış)** | `381,7 ms` | `146,5 ms` | **`96,9 ms`** |
| **CPU `preparing` (ortanca / tepe)** | `9,2 ms / 20,9 ms` | `6,3 ms / 15,2 ms` | **`6,3 ms`** |
| **`ERROR larp_gpu::regions` / çökme** | `0` *(11-14 Xid 109 riski)* | **`0` / 0 çökme** | **`0` / 0 çökme** |

> **Dürüst not:** Yukarıdaki sayılar aynı sistemde alınan gerçek açık-dünya sürüş loglarının (`rtx3060-linux/analyze-run.py`) çıktısıdır. Build v4 koşusunda upstream `linux/run.sh` varsayılan olarak `LARP_UPSCALER_SCALE=balanced` enjekte ettiği için Build v5'te `LARP_RESPECT_INI=1` ile bu kilit kaldırılmıştır; Build v5'in gerçek `1280×720` Quality ve isteğe bağlı `GPU Fast-Path` (`HOST_FLOAT=1` + `NATIVE16=1`) değerleri ayrı A/B koşularıyla ölçülecektir.

---

## Hızlı Başlangıç — `Tuxlarp` (GTK4 / Libadwaita Arayüzü)

Terminal ile uğraşmadan **Runtime Sürümü** (`v1.3.0-rc.1 Build v5` veya `v1.2.6-rc.2 Build v3 Eski Yedek`), **DLSS Quality / Balanced / Performance** ve isteğe bağlı **NVIDIA Ampere GPU Fast-Path (`HOST_FLOAT` + `NATIVE16`)** seçip başlatmak için yerleşik **`Tuxlarp`** başlatıcısını kullanabilirsiniz:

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
- **Runtime Sürümü seçicisi:** Yeni `v1.3.0-rc.1 — Build v5` ile eski yedek `v1.2.6-rc.2 — Build v3` arasında tek tıkla geçiş yapar.
- **Tek tıkla mod seçimi & kilitsiz F10:** `DLSS Quality (1280×720)`, `DLSS Balanced (1120×624)` veya `DLSS Performance (960×544)` — başlatmadan önce yalnızca `upscaler_mode` güncellenir ve `LARP_RESPECT_INI=1` ile F10 menüsü tamamen serbest kalır.
- **NVIDIA Ampere GPU Fast-Path anahtarı:** Varsayılan kapalıdır; açıldığında `LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1` ile varsayılan önbelleği bozmadan ayrı ~7,5 GB hızlı yol önbelleği oluşturur.
- **Tek tıkla Otomatik Kur / Onar:** Eksikse resmî `v1.3.0-linux-rc.1-linux-FULL.zip` paketini SHA-256 doğrulamalı indirip **DLSS, Streamline ve MFG Unlocker** DLL'lerini yerleştirir, yerel derlenmiş Build v5 `larp.exe` + 34 güncellenmiş gölge/RT DXIL + F10-uyumlu `linux/run.sh` dosyalarını atomik olarak üzerine koyar ve `settings.ini` profilini yedek alarak uygular.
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

oluşacaktır. Resmî **LARP `v1.3.0-linux-rc.1` Linux FULL paketini** ayrı bir çalışma klasörüne açıp (`bin/dlss`, `bin/streamline`, `bin/mfg` dahil), derlediğiniz `larp.exe`, `target/shader-replace/` ve `linux/run.sh` dosyalarını o klasöre kopyalayın:

```bash
# Örnek: LARP_RUNTIME_DIR=/yol/larp-v130-runtime
cp -f target/x86_64-pc-windows-msvc/release/larp.exe "$LARP_RUNTIME_DIR/bin/larp.exe"
cp -a target/shader-replace/. "$LARP_RUNTIME_DIR/bin/shader-replace/"
cp -f linux/run.sh "$LARP_RUNTIME_DIR/linux/run.sh"
```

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

İsteğe bağlı A/B testi olarak **NVIDIA Ampere GPU Fast-Path** (`LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1`, ayrı ~7,5 GB önbellek ısınmalı) denemek için:
```bash
LARP_HOST_FLOAT=1 LARP_SHADER_NATIVE16=1 LARP_RUNTIME_DIR="/yol/larp-v130-runtime" \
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
   - Bu derleme yeni shader çevirisi (`#2180`, `#3249`, `#772`, `LARP_LOOP_EXIT=1`, `LARP_JOIN_EDGES=1` ve `v1.3.0` kapsamlı önbellek anahtarı) içerdiği için **yalnızca ilk açılışta ~25–35 dakika** pipeline derlemesi yapılır (ilk ~2.000 ağır RT/compute shader yavaş görünür, kalan ~89.000 grafik pipeline hızla akar).
   - **İkinci açılıştan itibaren ~30 saniyede** doğrudan oyuna girersiniz.
   - `GPU Fast-Path` (`LARP_HOST_FLOAT=1` + `LARP_SHADER_NATIVE16=1`) etkinleştirilirse varsayılan önbelleği bozmadan ayrı bir önbellek anahtarıyla tek seferlik ısınma yapar (~7,5 GB ek disk alanı); kapatıldığında eski önbelleğe dönüş anlıktır.
2. **Oyun İçinde F10'dan Canlı DLSS Modu Değiştirmeyin (`#3064`):**
   - Oynarken canlı olarak `upscaler_mode` değiştirmek renderer sıfırlaması sırasında `larp_gpu::regions` hatalarına ve 2 saniyelik donmalara yol açabilir. Modu her zaman oyunu açmadan önce `Tuxlarp`, `launch-quality.sh` / `launch-balanced.sh` veya `apply-rtx3060-quality-settings.py` ile seçin.
3. **Kendi Oturumunuzu Ölçün:**
   - Oyundan çıktığınızda başlatıcı otomatik analiz basar; elle çalıştırmak için:
     ```bash
     python3 rtx3060-linux/analyze-run.py ~/.local/share/larp/play.log
     ```

---

## Bu Fork'taki Tüm Teknik Değişiklikler

### 1. Görsel Doğruluk, Kamera & NVIDIA Linux Düzeltmeleri
- **Güneş & yerel ışık kareli gölge çözümü (`#3121` + `#2941` + `#3096` + `#3958`):** NVIDIA 32-lane tiled-shadow çevirisi, `191ecaed66eea3b1` (`RWBuffer<uint>` + atomik `InterlockedOr`), `R8_UINT` 6+2 yerel ışık atlası bit yerleşimi ve `WaveActiveBallot` denoise kaydı düzeltmesi.
- **Islak yüzey kırmızı/pembe parıltı düzeltmesi (`#3249`):** NVIDIA + Wine/Proton'da point-sample → texel load dönüşümü ile ıslak yüzey renk taşması ve NaN blokları giderildi.
- **Küp yansıma & OOB view kelepçesi (`#2180`):** Linux/Proton'da küp yansımaları LOD 0'a sabitlenir, taşan mip/slice view'lar kelepçelenir (araç boyası kırmızı parıltı/kareler ve Xid 13 MMU fault koruması).
- **SSR 4×4 kare, SSR ters-bölüm & ScreenProbes/Quad düzeltmeleri (`#4059`, `#3251`, `#521` güvenli alt küme, `#2096`, `#2101`).**
- **Native First-Person (`#4181`):** Yerel görüş modu döngüsü, araç içi baş-kemiği kamerası ve Pause menüsünde 19 yeni kamera ayarı.

### 2. CPU Stutter, Çizim Kaydı, Bellek & Kuyruk Optimizasyonları
- **CPU Draw-Recording Mikro-Optimizasyon Paketi (`#4219`, `#4212`, `#4230`, `#4237`, `#4234`):** `draw.rs`, `list.rs`, `rt.rs`, `host.rs` ve `pipeline/host.rs` sıcak yollarında gereksiz kilit/tekrar/durum yükü azaltıldı.
- **Wine VRAM & Tam Ekran (`#4196`, `#4195`):** Wine alias-pool VRAM paylaşım eşiği 16 GiB'e çıkarıldı; borderless tam ekranda `WS_POPUP` / `WS_VISIBLE` düzeltildi.
- **`v1.3.0` `#3951` 4× paralel arşiv okuma:** Her `dstorage` iş parçacığı kendi dosya tanıtıcısını kullanır (`#3906` 16 MiB TLS scratch havuzuyla birleştirildi).
- **`staging.rs` + `heapfeed.rs` + `host.rs` (`0ba5c2a`, `5bc5b1b`):** Kare başına ~27.600 COM `AddRef`/`Release` kaldırıldı, bitişik 16B hizasız birleştirme (`extend_current`), discrete GPU inline-copy atlaması ve `LARP_PREP_PROFILE=1` telemetrisi.
- **Off-thread doku & mip hattı (`#3092` + 3 iş parçacıklı `larp-textures` detile havuzu) + ReBAR `GPU_UPLOAD` staging (`#4042`).**
- **Kuyruk örtüştürme & frame pacing (`#2253`, `#3986`, `#3987`, `#3906` seçici):** Copy-before-`tex_send`, kilitsiz `Host::sweep()`, 1/4-sayfa artımlı descriptor süpürme, lock-free `LOOSE_LEN`, 16 MiB parçalı shadow bırakma, 3-slot overlay ring ve yüksek çözünürlüklü `frame::wait`.

### 3. Ampere SM 8.6 GPU, Shader & RT/BVH Optimizasyonları
- **Wave32 bariyer & bitcode optimizasyonları (`#772`, `#3908`, `#3482`, `bf3abce`):** `LARP_W32_BARRIER_OPT=1` (`split_lds` bariyerlerinde ~%39,5 azalma), tek-lane `wave_base` + blok-0 prolog düzeltmesi (19.073 gerçek GTA VI shader'ında **0 panic** doğrulandı), `LARP_LOOP_EXIT=1` + `LARP_JOIN_EDGES=1`.
- **İsteğe bağlı NVIDIA Ampere GPU Fast-Path (`#484`/`#3354` `LARP_HOST_FLOAT=1` + `#3670` `LARP_SHADER_NATIVE16=1`):** Yerel `FMax`/`FMin`, `med3` clamp, sabitli `legacy_mul` ve yerel `f32 -> f16` `fptrunc`; v1.3.0 izole önbellek anahtarıyla (`#3099`, `#3755`) varsayılan önbelleği etkilemeden A/B testine hazır.
- **RT & BVH (`#3813`, `#995`, `#1444`, `#3497`, `#4021`, `#3513`):** 25 RT shader'da `RAY_FLAG_FORCE_OPAQUE`, release `rt_count()` atomik kaldırma, ReBAR VRAM-slab BLAS tablosu, zero-copy CoW BLAS paylaşımı ve NVIDIA+Wine `ALLOW_UPDATE` BLAS compaction Xid 13/109 düzeltmesi.

---

## Depo Yapısı (`rtx3060-linux/`)

| Dosya | Açıklama |
|---|---|
| [`rtx3060-linux/tuxlarp`](rtx3060-linux/tuxlarp) / [`tuxlarp.py`](rtx3060-linux/tuxlarp.py) | **Tuxlarp** GTK4 + Libadwaita başlatıcı, **Runtime Sürümü seçicisi** (v1.3.0 Build v5 ↔ v1.2.6-rc.2 Build v3 yedek), **GPU Fast-Path** anahtarı ve tek tıkla kurulum |
| [`rtx3060-linux/install-desktop.sh`](rtx3060-linux/install-desktop.sh) | Tuxlarp için uygulama menüsü (`.desktop`) kısayolu kurucusu |
| [`rtx3060-linux/profile-rtx3060-16gb.env`](rtx3060-linux/profile-rtx3060-16gb.env) | Doğrulanmış tüm `LARP_*` / `VKD3D_CONFIG` ortam değişkenleri (`LARP_RESPECT_INI=1` dahil) |
| [`rtx3060-linux/launch-quality.sh`](rtx3060-linux/launch-quality.sh) | Terminalden tek komutluk **DLSS Quality (`1280×720`)** başlatıcı + otomatik oturum analizi |
| [`rtx3060-linux/launch-balanced.sh`](rtx3060-linux/launch-balanced.sh) | Terminalden tek komutluk **DLSS Balanced (`1120×624`)** başlatıcı |
| [`rtx3060-linux/apply-rtx3060-quality-settings.py`](rtx3060-linux/apply-rtx3060-quality-settings.py) | Yedekli `settings.ini` profil aracı (`quality` / `balanced` / `performance` / `restore`) |
| [`rtx3060-linux/linux-16gb-tune.sh`](rtx3060-linux/linux-16gb-tune.sh) | 16 GB RAM + zram + THP + NVMe geçici Linux çekirdek ayarı |
| [`rtx3060-linux/analyze-run.py`](rtx3060-linux/analyze-run.py) | Saf oynanış / `p99` / `>100 ms` / `LARP_PREP_PROFILE` log analiz ve A/B karşılaştırma aracı |
