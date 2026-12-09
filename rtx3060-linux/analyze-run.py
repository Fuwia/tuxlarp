#!/usr/bin/env python3
"""LARP GTA VI gameplay telemetry analyzer and A/B comparator.

Separates gameplay windows (draws/frame >= 1000) from menu/loading windows,
tracks base FPS (never conflated with FG displayed FPS), p99/max frame times,
>100ms / >250ms spikes, CPU prepare spikes, GPU busy%, pipeline waits,
streaming refusals, VRAM and process RSS.
"""

import argparse
import json
import pathlib
import re
import shutil
import statistics
import sys
from datetime import datetime

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
PRESENTS_RE = re.compile(
    r"times between presents over (\d+) frames: shortest ([0-9.]+) ms, "
    r"median ([0-9.]+), 95th percentile ([0-9.]+), 99th ([0-9.]+), "
    r"longest ([0-9.]+); change from one to the next: median ([0-9.]+) ms, "
    r"95th percentile ([0-9.]+), largest ([0-9.]+)"
)
FPS_RE = re.compile(
    r"([0-9.]+) fps, ([0-9.]+) ms/frame \(([0-9.]+) ms preparing: "
    r"copies ([0-9.]+) ms ([0-9.]+) MB; ([0-9.]+) ms on the GPU; .*?\), "
    r"(\d+) draws/frame;.*card about (\d+)% busy"
)
VRAM_RE = re.compile(
    r"card's own in use (\d+) MB of a budget of (\d+) MB, "
    r"the PC's shared with the card in use (\d+) MB"
)
RSS_RE = re.compile(r"memory: process (\d+) MB private and resident")
PIPE_WAIT_RE = re.compile(
    r"waited for its pipeline in play ms=(\d+) made_by_this_thread=(true|false)"
    r".*?created_in_play_from_blob=(\d+).*?created_in_play_compiled=(\d+)"
    r".*?blocked_ms_total=([0-9.]+)"
)
PAGER_RE = re.compile(
    r"streamed memory: (\d+) refusals? of ([0-9.]+) MB in all for the title's budget"
)
WAIT_BUDGET_RE = re.compile(r"opt-in per-frame wait budget.*budget_ms=(\d+)")
PREP_PROF_RE = re.compile(
    r"prep profile \(LARP_PREP_PROFILE\), ms/frame: ask_once=([0-9.]+) steps=([0-9.]+) "
    r"flush_snap=([0-9.]+) tex_send=([0-9.]+) open_uses=([0-9.]+) copy_send=([0-9.]+) sparse_card=([0-9.]+)"
)


def parse_log(path: pathlib.Path, min_draws: int = 1000, pure_min_draws: int = 4000) -> dict:
    raw_lines = path.read_text(errors="replace").splitlines()
    lines = [ANSI_RE.sub("", l) for l in raw_lines if "setDynamicMFGParams" not in l]

    gameplay = []
    menu_windows = 0
    vram_peaks = [0, 0, 0]  # card_used, card_budget, shared_used
    rss_peak = 0
    pipe_waits = []
    pager_refusals = 0
    pager_refused_mb = 0.0
    wait_budget_ms = None
    tex_detail = None
    card_maps = None
    xid_or_removed = 0
    prep_prof = []
    fg_switched_since_last = False
    all_windows = []

    for i, l in enumerate(lines):
        if "card memory: streamed textures" in l:
            tex_detail = l.split("card memory:", 1)[1].strip()
        elif "card memory the CPU maps" in l:
            card_maps = l.split("larp_gpu::host:", 1)[-1].strip()
        elif "0x887A0005" in l or "device removed" in l.lower():
            xid_or_removed += 1
        elif "Frame Generation switched" in l or "DLSS: feature made" in l:
            fg_switched_since_last = True

        m_wb = WAIT_BUDGET_RE.search(l)
        if m_wb:
            wait_budget_ms = int(m_wb.group(1))

        m_v = VRAM_RE.search(l)
        if m_v:
            c, b, s = int(m_v.group(1)), int(m_v.group(2)), int(m_v.group(3))
            if c > vram_peaks[0]:
                vram_peaks = [c, b, s]

        m_r = RSS_RE.search(l)
        if m_r:
            rss_peak = max(rss_peak, int(m_r.group(1)))

        m_pw = PIPE_WAIT_RE.search(l)
        if m_pw:
            pipe_waits.append({
                "ms": int(m_pw.group(1)),
                "this_thread": m_pw.group(2) == "true",
                "from_blob": int(m_pw.group(3)),
                "compiled": int(m_pw.group(4)),
                "blocked_total_ms": float(m_pw.group(5)),
            })

        m_pg = PAGER_RE.search(l)
        if m_pg:
            pager_refusals += int(m_pg.group(1))
            pager_refused_mb += float(m_pg.group(2))

        m_pp = PREP_PROF_RE.search(l)
        if m_pp:
            prep_prof.append([float(m_pp.group(k)) for k in range(1, 8)])

        m_p = PRESENTS_RE.search(l)
        if m_p:
            fg_in_win = fg_switched_since_last
            fg_switched_since_last = False
            fps = prep = gpu_sync = draws = busy = None
            for j in range(i + 1, min(i + 5, len(lines))):
                m_f = FPS_RE.search(lines[j])
                if m_f:
                    fps = float(m_f.group(1))
                    prep = float(m_f.group(3))
                    gpu_sync = float(m_f.group(6))
                    draws = int(m_f.group(7))
                    busy = int(m_f.group(8))
                    break
            if draws is None:
                continue
            win = {
                "frames": int(m_p.group(1)),
                "med_ms": float(m_p.group(3)),
                "p95_ms": float(m_p.group(4)),
                "p99_ms": float(m_p.group(5)),
                "max_ms": float(m_p.group(6)),
                "max_jump_ms": float(m_p.group(9)),
                "fps": fps,
                "prep_ms": prep,
                "gpu_sync_ms": gpu_sync,
                "draws": draws,
                "busy": busy,
                "fg_switched": fg_in_win,
            }
            all_windows.append(win)
            if draws < min_draws:
                menu_windows += 1
                continue
            gameplay.append(win)

    pure_gameplay = []
    for idx, win in enumerate(all_windows):
        prev_fg = idx > 0 and all_windows[idx - 1]["fg_switched"]
        next_fg = idx + 1 < len(all_windows) and all_windows[idx + 1]["fg_switched"]
        if win["draws"] >= pure_min_draws and not win["fg_switched"] and not prev_fg and not next_fg:
            pure_gameplay.append(win)
    # Fallback: if frequent menu toggles make every window adjacent to a toggle,
    # still report draws >= pure_min_draws without an in-window FG switch.
    pure_mode = "strict"
    if not pure_gameplay:
        pure_gameplay = [w for w in all_windows if w["draws"] >= pure_min_draws and not w["fg_switched"]]
        pure_mode = "no-in-window-fg"

    summary = {
        "name": path.name,
        "gameplay_windows": len(gameplay),
        "menu_windows": menu_windows,
        "pure_windows": len(pure_gameplay),
        "pure_mode": pure_mode,
        "vram_peak_mb": vram_peaks[0],
        "vram_budget_mb": vram_peaks[1],
        "shared_peak_mb": vram_peaks[2],
        "rss_peak_mb": rss_peak,
        "pipe_waits": len(pipe_waits),
        "pipe_wait_max_ms": max((w["ms"] for w in pipe_waits), default=0),
        "pipe_blocked_total_ms": max((w["blocked_total_ms"] for w in pipe_waits), default=0.0),
        "pager_refusals": pager_refusals,
        "pager_refused_mb": pager_refused_mb,
        "wait_budget_ms": wait_budget_ms,
        "tex_detail": tex_detail or "unknown",
        "card_maps": card_maps or "unknown",
        "device_removed": xid_or_removed,
        "prep_prof": prep_prof,
    }

    if gameplay:
        fps_vals = [w["fps"] for w in gameplay]
        p99_vals = [w["p99_ms"] for w in gameplay]
        max_vals = [w["max_ms"] for w in gameplay]
        prep_vals = [w["prep_ms"] for w in gameplay]
        busy_vals = [w["busy"] for w in gameplay]
        draws_vals = [w["draws"] for w in gameplay]
        summary.update({
            "fps_med": statistics.median(fps_vals),
            "fps_min": min(fps_vals),
            "fps_max": max(fps_vals),
            "p99_med_ms": statistics.median(p99_vals),
            "p99_worst_ms": max(p99_vals),
            "longest_ms": max(max_vals),
            "win_over_100ms": sum(1 for v in max_vals if v >= 100.0),
            "win_over_250ms": sum(1 for v in max_vals if v >= 250.0),
            "prep_med_ms": statistics.median(prep_vals),
            "prep_max_ms": max(prep_vals),
            "busy_med": statistics.median(busy_vals),
            "busy_min": min(busy_vals),
            "draws_med": statistics.median(draws_vals),
        })
    if pure_gameplay:
        p_fps = [w["fps"] for w in pure_gameplay]
        p_p99 = [w["p99_ms"] for w in pure_gameplay]
        p_max = [w["max_ms"] for w in pure_gameplay]
        p_prep = [w["prep_ms"] for w in pure_gameplay]
        p_busy = [w["busy"] for w in pure_gameplay]
        p_draws = [w["draws"] for w in pure_gameplay]
        summary.update({
            "pure_fps_med": statistics.median(p_fps),
            "pure_p99_med_ms": statistics.median(p_p99),
            "pure_longest_ms": max(p_max),
            "pure_over_100ms": sum(1 for v in p_max if v >= 100.0),
            "pure_over_250ms": sum(1 for v in p_max if v >= 250.0),
            "pure_prep_med_ms": statistics.median(p_prep),
            "pure_prep_max_ms": max(p_prep),
            "pure_busy_med": statistics.median(p_busy),
            "pure_busy_min": min(p_busy),
            "pure_draws_med": statistics.median(p_draws),
        })
    return summary


def print_single(s: dict) -> None:
    print(f"=== {s['name']} ===")
    print(f"  Oynanış penceresi (>=1000 draw): {s['gameplay_windows']}  (menü/yükleme hariç tutulan: {s['menu_windows']})")
    if s["gameplay_windows"] == 0:
        print("  UYARI: Oynanış telemetrisi bulunamadı (LARP_LOG=info etkin mi?).")
        return
    print(f"  Temel FPS (FG hariç) : ortanca {s['fps_med']:.1f}  (min {s['fps_min']:.1f} / max {s['fps_max']:.1f})")
    print(f"  p99 kare süresi      : pencere ortancası {s['p99_med_ms']:.1f} ms  (en kötü p99: {s['p99_worst_ms']:.1f} ms)")
    print(f"  En uzun kare (max)   : {s['longest_ms']:.1f} ms")
    print(f"  >100 ms pencere      : {s['win_over_100ms']}/{s['gameplay_windows']}  ({100*s['win_over_100ms']/s['gameplay_windows']:.1f}%)")
    print(f"  >250 ms pencere      : {s['win_over_250ms']}/{s['gameplay_windows']}  ({100*s['win_over_250ms']/s['gameplay_windows']:.1f}%)")
    print(f"  CPU preparing        : ortanca {s['prep_med_ms']:.1f} ms  (tepe {s['prep_max_ms']:.1f} ms)")
    print(f"  GPU busy             : ortanca %{s['busy_med']:.0f}  (en düşük %{s['busy_min']:.0f})")
    print(f"  Çizim/kare (ortanca) : {s['draws_med']:.0f}")
    if s["pure_windows"] > 0:
        tag = ">=4000 draw, FG-geçişsiz" if s["pure_mode"] == "strict" else ">=4000 draw, pencere-içi FG-geçişsiz"
        print(
            f"  Saf oynanış ({tag}, {s['pure_windows']} pencere): "
            f"FPS ortanca {s['pure_fps_med']:.1f} | p99 {s['pure_p99_med_ms']:.1f} ms | "
            f"max {s['pure_longest_ms']:.1f} ms | >100ms {s['pure_over_100ms']}/{s['pure_windows']} "
            f"| >250ms {s['pure_over_250ms']}/{s['pure_windows']} | "
            f"prep {s['pure_prep_med_ms']:.1f} ms (tepe {s['pure_prep_max_ms']:.1f}) | "
            f"GPU busy %{s['pure_busy_med']:.0f} (min %{s['pure_busy_min']:.0f})"
        )
    print(f"  Pipeline bekleme     : {s['pipe_waits']} kez >=250ms  (en uzun {s['pipe_wait_max_ms']} ms, toplam blok {s['pipe_blocked_total_ms']:.1f} ms)")
    print(f"  Streamed mem reddi   : {s['pager_refusals']} red ({s['pager_refused_mb']:.1f} MB)")
    print(f"  Tepe VRAM / RSS      : VRAM {s['vram_peak_mb']}/{s['vram_budget_mb']} MB (+{s['shared_peak_mb']} MB shared) | Process RSS {s['rss_peak_mb']} MB")
    wb = f"{s['wait_budget_ms']}ms" if s['wait_budget_ms'] is not None else "off"
    print(f"  Ayarlar              : wait_budget={wb} | {s['tex_detail']} | {s['card_maps']}")
    if s["prep_prof"]:
        labels = ["ask_once", "steps", "flush_snap", "tex_send", "open_uses", "copy_send", "sparse_card"]
        meds = [statistics.median([row[i] for row in s["prep_prof"]]) for i in range(7)]
        peaks = [max(row[i] for row in s["prep_prof"]) for i in range(7)]
        parts = ", ".join(f"{labels[i]}={meds[i]:.2f}(max {peaks[i]:.2f})" for i in range(7))
        print(f"  Prep alt-kırılım (ms): {parts}")
    if s["device_removed"]:
        print(f"  UYARI: {s['device_removed']} kez device-removed / 0x887A0005 görüldü!")


def print_compare(a: dict, b: dict) -> None:
    print(f"\n{'Metrik':<28} | {a['name']:<24} | {b['name']:<24} | Fark (B - A)")
    print("-" * 96)
    if a["gameplay_windows"] == 0 or b["gameplay_windows"] == 0:
        print("Karşılaştırma için her iki logda da oynanış telemetrisi olmalı.")
        return
    rows = [
        ("Oynanış penceresi", a["gameplay_windows"], b["gameplay_windows"], "d", ""),
        ("p99 ortanca (ms)", a["p99_med_ms"], b["p99_med_ms"], ".1f", " ms"),
        ("En uzun kare (ms)", a["longest_ms"], b["longest_ms"], ".1f", " ms"),
        (">100ms pencere (%)", 100 * a["win_over_100ms"] / a["gameplay_windows"], 100 * b["win_over_100ms"] / b["gameplay_windows"], ".1f", "%"),
        (">250ms pencere (%)", 100 * a["win_over_250ms"] / a["gameplay_windows"], 100 * b["win_over_250ms"] / b["gameplay_windows"], ".1f", "%"),
        ("Temel FPS ortanca", a["fps_med"], b["fps_med"], ".1f", " fps"),
        ("CPU preparing ortanca (ms)", a["prep_med_ms"], b["prep_med_ms"], ".1f", " ms"),
        ("CPU preparing tepe (ms)", a["prep_max_ms"], b["prep_max_ms"], ".1f", " ms"),
        ("GPU busy ortanca (%)", a["busy_med"], b["busy_med"], ".0f", "%"),
        ("GPU busy en düşük (%)", a["busy_min"], b["busy_min"], ".0f", "%"),
        ("Pipeline >=250ms bekleme", a["pipe_waits"], b["pipe_waits"], "d", ""),
        ("Streamed mem reddi", a["pager_refusals"], b["pager_refusals"], "d", ""),
        ("Tepe VRAM (MB)", a["vram_peak_mb"], b["vram_peak_mb"], "d", " MB"),
        ("Tepe Process RSS (MB)", a["rss_peak_mb"], b["rss_peak_mb"], "d", " MB"),
    ]
    for label, va, vb, fmt, unit in rows:
        diff = vb - va
        sign = "+" if diff > 0 else ""
        print(f"{label:<28} | {format(va, fmt) + unit:<24} | {format(vb, fmt) + unit:<24} | {sign}{format(diff, fmt)}{unit}")


def main() -> int:
    ap = argparse.ArgumentParser(description="LARP GTA VI log analiz ve A/B karşılaştırma aracı")
    ap.add_argument("logs", nargs="*", help="İncelenecek 1 veya 2 log dosyası (boş bırakılırsa ~/.local/share/larp/play.log)")
    ap.add_argument("--save", metavar="NAME", help="Mevcut play.log dosyasını work/ab-runs/<NAME>.log olarak arşivle")
    ap.add_argument("--json", action="store_true", help="Özet metrikleri makine-okunur JSON dizisi olarak yazdır")
    args = ap.parse_args()

    default_log = pathlib.Path.home() / ".local/share/larp/play.log"
    ab_dir = pathlib.Path(__file__).resolve().parent.parent / "work" / "ab-runs"

    if args.save:
        ab_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dst = ab_dir / f"{stamp}-{args.save}.log"
        shutil.copy2(default_log, dst)
        print(f"Arşivlendi: {dst}")
        targets = [dst]
    elif not args.logs:
        targets = [default_log]
    else:
        targets = [pathlib.Path(p) for p in args.logs]

    parsed = [parse_log(p) for p in targets]
    if args.json:
        out = []
        for s in parsed:
            item = {k: v for k, v in s.items() if k != "prep_prof"}
            if s["prep_prof"]:
                labels = ["ask_once", "steps", "flush_snap", "tex_send", "open_uses", "copy_send", "sparse_card"]
                item["prep_prof_med"] = {labels[i]: round(statistics.median([row[i] for row in s["prep_prof"]]), 2) for i in range(7)}
                item["prep_prof_max"] = {labels[i]: round(max(row[i] for row in s["prep_prof"]), 2) for i in range(7)}
            out.append(item)
        print(json.dumps(out, ensure_ascii=False))
        return 0
    for s in parsed:
        print_single(s)
    if len(parsed) == 2:
        print_compare(parsed[0], parsed[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
