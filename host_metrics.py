import glob
import os


def read_cpu_load_1m() -> float:
    """Read 1-minute load average from /proc/loadavg or os.getloadavg()."""
    if os.path.exists("/proc/loadavg"):
        with open("/proc/loadavg", "r", encoding="utf-8") as f:
            parts = f.read().strip().split()
            return round(float(parts[0]), 2)
    return round(float(os.getloadavg()[0]), 2)


def read_memory_usage_pct() -> float:
    """Calculate RAM usage percentage from /proc/meminfo."""
    mem_total = 0.0
    mem_available = 0.0

    if os.path.exists("/proc/meminfo"):
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem_total = float(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    mem_available = float(line.split()[1])
                if mem_total > 0 and mem_available > 0:
                    break

    if mem_total <= 0:
        return 0.0

    used_pct = ((mem_total - mem_available) / mem_total) * 100.0
    return round(used_pct, 2)


def read_cpu_temp_c() -> float | None:
    """Read CPU/thermal zone temperature in Celsius if exposed by the kernel."""
    for path in sorted(glob.glob("/sys/class/thermal/thermal_zone*/temp")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = float(f.read().strip())
                temp_c = raw / 1000.0 if raw > 1000 else raw
                if 5.0 <= temp_c <= 125.0:
                    return round(temp_c, 2)
        except (OSError, ValueError):
            continue
    return None


def collect_host_snapshot() -> dict:
    """Collect current Ubuntu host telemetry metrics."""
    snapshot = {
        "cpu_load": read_cpu_load_1m(),
        "memory_pct": read_memory_usage_pct(),
    }
    temp = read_cpu_temp_c()
    if temp is not None:
        snapshot["cpu_temp_c"] = temp
    return snapshot
