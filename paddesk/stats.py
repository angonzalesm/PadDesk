"""Métricas del sistema: CPU, RAM, red, discos, procesos y GPU NVIDIA."""
import platform
import shutil
import subprocess
import threading
import time

import psutil

from .log import log
from .paths import IS_WIN

NO_WINDOW = 0x08000000 if IS_WIN else 0


def _cpu_name():
    if IS_WIN:
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                               r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        except Exception:
            pass
    return platform.processor() or "CPU"


class Gpu:
    """GPU NVIDIA vía nvidia-smi. Otras marcas: no disponible."""

    def __init__(self):
        self.exe = shutil.which("nvidia-smi")
        if not self.exe and IS_WIN:
            for p in (r"C:\Windows\System32\nvidia-smi.exe",
                      r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
                if shutil.which(p):
                    self.exe = p
                    break
        self.available = bool(self.exe)

    def read(self):
        if not self.available:
            return None
        try:
            out = subprocess.run(
                [self.exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=3, creationflags=NO_WINDOW).stdout
            name, util, used, total, temp = [x.strip() for x in out.splitlines()[0].split(",")]
            return {"name": name.replace("NVIDIA ", "").replace("GeForce ", ""), "pct": float(util),
                    "memUsedGb": round(float(used) / 1024, 1), "memTotalGb": round(float(total) / 1024, 1),
                    "temp": float(temp)}
        except Exception as e:
            log.info("[gpu] no se pudo leer nvidia-smi: %s", e)
            self.available = False
            return None


class Stats:
    HIST = 60

    def __init__(self):
        self.state = {}
        self.cpu_hist, self.down_hist = [], []
        self.procs, self.disks, self.gpu_data = [], [], None
        self.tick = 0
        self.ncpu = psutil.cpu_count() or 1
        self.cpu_name = _cpu_name()
        self.gpu = Gpu()
        psutil.cpu_percent(None)
        self.last_net = psutil.net_io_counters()
        self.last_t = time.time()
        self.sample()
        threading.Thread(target=self._loop, daemon=True, name="stats").start()

    def _loop(self):
        while True:
            time.sleep(1)
            try:
                self.sample()
            except Exception as e:
                log.warning("[stats] %s", e)

    def _read_disks(self):
        out = []
        for p in psutil.disk_partitions(all=False):
            if IS_WIN and ("cdrom" in p.opts or not p.fstype):
                continue
            if not IS_WIN and p.mountpoint not in ("/", "/home"):
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except Exception:
                continue
            out.append({"name": p.mountpoint.rstrip("\\") or p.mountpoint, "pct": round(u.percent, 1),
                        "freeGb": round(u.free / 1e9, 1), "totalGb": round(u.total / 1e9, 1)})
            if len(out) >= 4:
                break
        return out

    def _read_procs(self):
        groups = {}
        for p in psutil.process_iter(["name"]):
            try:
                name = p.info["name"] or "?"
                if name in ("System Idle Process", "Idle", "System", "Registry", "Memory Compression"):
                    continue
                g = groups.setdefault(name, {"cpu": 0.0, "procs": []})
                g["cpu"] += p.cpu_percent(None) / self.ncpu
                g["procs"].append(p)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        top = sorted(groups.items(), key=lambda kv: kv[1]["cpu"], reverse=True)[:6]
        rows = []
        for name, g in top:
            mem = 0
            for p in g["procs"]:
                try:
                    mem += p.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            rows.append({"name": name[:-4] if name.lower().endswith(".exe") else name,
                         "cpu": round(g["cpu"], 1), "memMb": int(mem / 1048576)})
        return rows

    def sample(self):
        now = time.time()
        cpu = psutil.cpu_percent(None)
        vm = psutil.virtual_memory()
        net = psutil.net_io_counters()
        dt = max(now - self.last_t, 0.001)
        down = max(0, (net.bytes_recv - self.last_net.bytes_recv) / dt)
        up = max(0, (net.bytes_sent - self.last_net.bytes_sent) / dt)
        self.last_net, self.last_t = net, now
        self.cpu_hist = (self.cpu_hist + [round(cpu, 1)])[-self.HIST:]
        self.down_hist = (self.down_hist + [int(down)])[-self.HIST:]

        self.tick += 1
        if self.tick % 3 == 1:
            try:
                self.procs = self._read_procs()
            except Exception as e:
                log.warning("[procs] %s", e)
        if self.tick % 10 == 1:
            try:
                self.disks = self._read_disks()
            except Exception as e:
                log.warning("[discos] %s", e)
        if self.gpu.available and self.tick % 2 == 1:
            self.gpu_data = self.gpu.read()

        batt = None
        try:
            b = psutil.sensors_battery()
            if b is not None:
                batt = {"pct": round(b.percent), "plugged": bool(b.power_plugged)}
        except Exception:
            pass

        self.state = {
            "cpu": round(cpu, 1), "cpuHist": self.cpu_hist, "cpuName": self.cpu_name, "cores": self.ncpu,
            "ramPct": round(vm.percent, 1),
            "ramUsedGb": round((vm.total - vm.available) / 1073741824, 1),
            "ramTotalGb": round(vm.total / 1073741824, 1),
            "netDown": int(down), "netUp": int(up), "downHist": self.down_hist,
            "disks": self.disks, "procs": self.procs, "gpu": self.gpu_data,
            "uptimeSec": int(now - psutil.boot_time()), "battery": batt,
        }
