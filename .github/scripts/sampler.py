import os, time, platform, urllib.request, datetime as dt
import psutil
from pymongo import MongoClient

E = os.environ.get
stop = os.path.join(E("RUNNER_TEMP", "/tmp"), "telemetry.stop")
base = {"run": E("RUN_KEY") or E("GITHUB_RUN_ID"), "repo": E("GITHUB_REPOSITORY"),
        "workflow": E("GITHUB_WORKFLOW"), "job": E("GITHUB_JOB"),
        "runner": E("RUNNER_NAME"), "os": E("RUNNER_OS"), "arch": E("RUNNER_ARCH")}
col = MongoClient(E("MONGO_URI"), serverSelectionTimeoutMS=8000)["pipeline-telemetry"]["samples"]
def cpu_model():
    try:
        for l in open("/proc/cpuinfo"):
            if l.startswith("model name"):
                return l.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor()

now = lambda: dt.datetime.now(dt.timezone.utc)

try: ip = urllib.request.urlopen("https://ifconfig.me/ip", timeout=5).read().decode()
except Exception: ip = None
col.insert_one({**base, "type": "meta", "ts": now(), "ip": ip, "cpus": psutil.cpu_count(),
                "mem_total_mb": psutil.virtual_memory().total >> 20,
                "cpu_model": cpu_model(), "py": platform.python_version(), "executor": E("EXECUTOR"), "build_mode": E("BUILD_MODE"), "cache_state": E("CACHE_STATE")})

def flush(buf):
    if buf:
        try: col.insert_many(buf)
        except Exception: pass
        buf.clear()

pd, pn, buf, last = psutil.disk_io_counters(), psutil.net_io_counters(), [], time.time()
psutil.cpu_percent()
while not os.path.exists(stop):
    time.sleep(1)
    m, d, n = psutil.virtual_memory(), psutil.disk_io_counters(), psutil.net_io_counters()
    buf.append({**base, "type": "sample", "ts": now(),
        "cpu_pct": psutil.cpu_percent(), "mem_pct": m.percent, "mem_used_mb": m.used >> 20,
        "load1": psutil.getloadavg()[0], "procs": len(psutil.pids()),
        "disk_r_mb": (d.read_bytes - pd.read_bytes) / 2**20,
        "disk_w_mb": (d.write_bytes - pd.write_bytes) / 2**20,
        "net_rx_mb": (n.bytes_recv - pn.bytes_recv) / 2**20,
        "net_tx_mb": (n.bytes_sent - pn.bytes_sent) / 2**20})
    pd, pn = d, n
    if time.time() - last > 10: flush(buf); last = time.time()
flush(buf)
col.insert_one({**base, "type": "done", "ts": now()})
