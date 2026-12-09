#!/usr/bin/env bash
set -euo pipefail

# Temporary Linux VM / zram / THP / NVMe tuning for 16 GB RAM + NVIDIA open kernel.
# All changes revert cleanly on reboot.
# Usage: sudo ./linux-16gb-tune.sh [nvme_block_dev]

if [[ "$(id -u)" -ne 0 ]]; then
    echo "Run as root: sudo $0" >&2
    exit 1
fi

nvme_dev="${1:-nvme0n1}"
min_map_count=1048576

echo "=== Before ==="
sysctl vm.swappiness vm.vfs_cache_pressure vm.page-cluster vm.max_map_count
echo -n "THP: "; cat /sys/kernel/mm/transparent_hugepage/enabled
[[ -f "/sys/block/$nvme_dev/queue/scheduler" ]] && { echo -n "$nvme_dev sched: "; cat "/sys/block/$nvme_dev/queue/scheduler"; }

sysctl -w vm.swappiness=60
sysctl -w vm.vfs_cache_pressure=125
sysctl -w vm.page-cluster=0

cur_map_count=$(sysctl -n vm.max_map_count 2>/dev/null || echo 0)
if [[ "$cur_map_count" =~ ^[0-9]+$ ]] && (( cur_map_count < min_map_count )); then
    sysctl -w "vm.max_map_count=$min_map_count"
fi

echo madvise > /sys/kernel/mm/transparent_hugepage/enabled

if [[ -w "/sys/block/$nvme_dev/queue/scheduler" ]]; then
    echo none > "/sys/block/$nvme_dev/queue/scheduler"
fi

echo "=== After ==="
sysctl vm.swappiness vm.vfs_cache_pressure vm.page-cluster vm.max_map_count
echo -n "THP: "; cat /sys/kernel/mm/transparent_hugepage/enabled
[[ -f "/sys/block/$nvme_dev/queue/scheduler" ]] && { echo -n "$nvme_dev sched: "; cat "/sys/block/$nvme_dev/queue/scheduler"; }
