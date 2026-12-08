# LARP RTX 3060 12 GB + Ryzen 5 3600 + 16 GB RAM (Linux / Proton) Optimization Branch

Fork base: **`v1.2.6-linux-rc.2` (`7531692`)** (includes `LARP_TITLE_TEXTURES_IN_HEAPS=1` fix for NVIDIA Xid 13 / MMU Fault `#1181`).

> **Zero proprietary files:** This repository contains only open-source LARP code, shell/Python tooling, and benchmark documentation. No game files, Windows DLLs, NVIDIA/Streamline DLLs, or user saves are committed.

---

## Reference Hardware & Target
- **GPU:** NVIDIA GeForce RTX 3060 12 GB (Ampere GA106 / SM 8.6, 28 SMs, no FP8 Tensor Cores)
- **CPU:** AMD Ryzen 5 3600 (6C/12T Zen 2, 2×3-core CCX)
- **RAM:** 16 GB DDR4 (15.5 GiB usable) + 15.6 GiB `zram0` (`zstd`)
- **Storage:** NVMe SSD
- **OS / Driver:** CachyOS Linux 7.3.6, NVIDIA open kernel `620.73.04`
- **Target:** `1920×1080`, `--console series-s`, DLSS Performance (`960×544 → 1920×1080`), DLSS FG 2×, 60 FPS cap — prioritizing driving stutter reduction (`p99`, `>100 ms` / `>250 ms` spikes) first, then base FPS, without lowering traffic density or visual quality.

---

## Key Audit Findings (Verified from Logs, Kernel Journal & LARP Source)

1. **DLSS Preset `M` (DLSS 4.5 FP8 Transformer) Penalty on Ampere (`crates/larp-gpu/src/dlss.rs:352`):**
   - LARP defaults to `PRESET_M = 13`. On RTX 3060 (no FP8 Tensor Cores), `layer: DLSS upscaling` measured **`2.82 ms/frame`** (peak **`3.03 ms`**) in heavy traffic at `960×544 → 1080p`.
   - Switching to **`LARP_DLSS_PRESET=K`** (DLSS 4.0 1st-gen Transformer, official RTX 30 recommendation) is our primary lossless GPU optimization candidate.
2. **16 GB RAM + zram Commit-Guard Blindness (`crates/larp-gpu/src/pipeline/make.rs:452-497`):**
   - Retaining ~4,900 drawn graphics pipelines adds **~2.3–2.5 GiB private resident RAM** before leaving the title menu (`3.0 → 5.5 GiB`, growing to `9.26 GiB` in driving).
   - Under Wine + 15.6 GiB `zram0`, `K32GetPerformanceInfo` sees `31.1 GiB` commit limit (`16+ GiB` headroom), so LARP's 4 GiB OOM guard never triggers while physical RAM saturates and thrashes `zstd` zram (contributing to `NVRM Out of memory [NV_ERR_NO_MEMORY] @ system_mem.c:555`).
   - Mitigation: **`LARP_KEEP_DRAWN_PIPELINES=0`** + **`LARP_PIPELINE_WAIT_MS=16`** + **`LARP_HOST_RAM_FLOOR_MB=1536`**.
3. **`linux/run.sh` Bypasses `dstorage.rs` 16 GB RAM Cap:**
   - `dstorage.rs:453-477` caps `<=16 GiB` PCs to **4 workers / 32 MiB staging**, but `linux/run.sh` unconditionally exports **8 workers / 128 MiB staging**.
   - Mitigation: explicitly export **`LARP_DSTORAGE_WORKERS=4`** and **`LARP_DSTORAGE_STAGING_MB=32`**.
4. **Ryzen 5 3600 (6C/12T) Oversubscription & Lock Contention:**
   - Default `LARP_SUBRENDER_WORKERS=8` + 8 dstorage + 4 pipeline + `ABOVE_NORMAL` XMA audio thread oversubscribes 6 physical cores and spikes `preparing` from `4–5 ms` to `15–38 ms` (dropping GPU `busy%` from `98%` to `59–83%`).
   - Mitigation: **`LARP_SUBRENDER_WORKERS=6`** (matches 6 physical cores while keeping `subrender.rs`'s `async_compute=0` patch active), **`LARP_DESCRIPTOR_STRIPES=1`** (1,024 hashed locks vs 64), **`LARP_COPY_MEMO=1`**, **`LARP_TEXTURE_AT_CACHE=1`**, **`LARP_XMA_PRIORITY=0`**, **`LARP_TITLE_MEMORY=title`**.
5. **BAR1 = 256 MiB (Resizable BAR OFF):**
   - `VKD3D_CONFIG="pipeline_library_app_cache,no_upload_hvv"` avoids thrashing the 256 MiB BAR1 aperture with UPLOAD heap buffers until ReBAR is enabled in BIOS.
6. **Lossless Shader Register Optimization Disabled on Wine (`crates/larp-shader/src/emit/mod.rs:200-234`):**
   - **`LARP_LOOP_EXIT=1`** + **`LARP_JOIN_EDGES=1`** are enabled on Windows but disabled on Wine; top Ampere shaders (`2fe078146e7045ff` 49 loops / 113 VGPR, `a53a7977fe762268` 46 loops / 114 VGPR, `3b8e20bfbc47af72` 125 VGPR) suffer severe register pressure / occupancy loss.
7. **Proton Version & `Xid 109` Hangs (`linux/common.sh:271-301`):**
   - `GE-Proton 11` earlier than `11-16` bundles a `vkd3d-proton` `dxil-spirv` bug that can mistranslate shaders and trigger NVIDIA **`Xid 109 CTX SWITCH TIMEOUT`**. Use **`GE-Proton 11-16+`** (or `Proton - Experimental` when not using `PROTON_NVIDIA_NVCUDA=1`).

---

## Included Files
- `rtx3060-linux/profile-rtx3060-16gb.env` — Tuned runtime environment variables (Tier 1, cache-preserving; optional Tier 2 `LARP_LOOP_EXIT=1` + `LARP_JOIN_EDGES=1`).
- `rtx3060-linux/linux-16gb-tune.sh` — Temporary (reverts on reboot) Linux VM/zram/THP/NVMe tuning script for 16 GB RAM hosts.
- `rtx3060-linux/analyze-run.py` — Gameplay-only (`>=1000 draws/frame`) telemetry parser & A/B run comparator (base FPS separated from FG).

---

## Baseline Measurements (Pre-Tuning, Official RC.2)

| Run | Gameplay Windows | Base FPS (median) | p99 (window median) | Longest Frame | >100 ms Windows | >250 ms Windows | CPU `preparing` (med / peak) | Peak VRAM / RSS | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `rc2-reflex-baseline-final` | 90 | 16.5 | 82.3 ms | 2840.1 ms | 33.3% (30/90) | 3.3% (3/90) | 8.4 / 37.9 ms | 9436 MB / 9260 MB | `texture_detail=2 levels down`, 162,759 pager refusals, 1× 2803 ms pipeline stall |
| `test0-baseline` (short route) | 16 | 17.1 | 78.9 ms | 381.7 ms | 37.5% (6/16) | 12.5% (2/16) | 7.0 / 20.9 ms | 8487 MB / 8360 MB | `texture_detail=full`, GE-Proton 11-14 |
| `test1-wait16ms` (short route) | 20 | 16.4 | 87.9 ms | 205.1 ms | 55.0% (11/20) | 0.0% (0/20) | 13.6 / 26.6 ms | 8342 MB / 8459 MB | `LARP_PIPELINE_WAIT_MS=16` alone, `texture_detail=full` |

*(Tuned Tier 1 / Tier 2 / ReBAR / Rust-patch A/B results will be added here only after controlled same-route measurements.)*

---

## Planned Code-Level Work (Phase 2 on RC.2 Base)
1. `LARP_PREP_PROFILE=1`: Lightweight sub-phase breakdown of `SUBMISSION_US[0]` (`AskOnce` vs `TextureSend` vs `SmallAndHeapSend` vs `OpenUses`).
2. `heapfeed` + `staging`: Eliminate ~27,600 per-cut COM `AddRef`/`Release` calls/frame and implement verified CPU-only region coalescing (targeting 11,700–13,800 → ~160–250 `CopyBufferRegion` calls/frame).
3. `a53a7977fe762268` (`CS_IrradianceCache_Shade`, 1.84–3.58 ms/f): Lossless Wave32 Ampere HLSL replacement halving `GroupMemoryBarrierWithGroupSync()` passes.
