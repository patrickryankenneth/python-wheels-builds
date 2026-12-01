import os, time, platform, urllib.request, datetime as dt
import psutil
from pymongo import MongoClient

E = os.environ.get
stop = os.path.join(E("RUNNER_TEMP", "/tmp"), "telemetry.stop")
base = {"run": E("RUN_KEY") or E("GITHUB_RUN_ID"), "repo": E("GITHUB_REPOSITORY"),
        "workflow": E("GITHUB_WORKFLOW"), "job": E("GITHUB_JOB"),
        "gh_run_id": E("GITHUB_RUN_ID"), "runner": E("RUNNER_NAME"), "os": E("RUNNER_OS"), "arch": E("RUNNER_ARCH")}
col = MongoClient(E("MONGO_URI"), serverSelectionTimeoutMS=8000)["pipeline-telemetry"]["samples"]
def cpu_model():
    try:
        for l in open("/proc/cpuinfo"):
            if l.startswith("model name"):
                return l.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor()


def cg_cpus():
    # CPU limit visible to this process: cgroup v2 cpu.max, else cpuset, else host count
    try:
        q, per = open("/sys/fs/cgroup/cpu.max").read().split()
        if q != "max":
            return max(1, round(int(q) / int(per)))
    except Exception:
        pass
    try:
        return len(os.sched_getaffinity(0))
    except Exception:
        return psutil.cpu_count()

CPUS = int(E("CPUS") or cg_cpus())
INTERVAL = float(E("SAMPLE_INTERVAL") or 1)

CG = E("CGROUP_PATH")
CGD = None
CGF = os.path.join(E("RUNNER_TEMP", "/tmp"), "cgroup.path")

def cgd():
    if CG:
        return "/sys/fs/cgroup" + CG
    try:
        v = open(CGF).read().strip()
        return "/sys/fs/cgroup" + v if v else None
    except Exception:
        return None
_last = [None, None]

def _rd(f):
    return open(CGD + "/" + f).read()

def cg_sample(hcpu, hmem):
    global CGD
    new = cgd()
    if new != CGD:
        CGD = new
        _last[0] = None
    out = {"host_cpu_pct": hcpu, "host_mem_used_mb": hmem, "cpu_pct": hcpu, "mem_used_mb": hmem}
    if not CGD:
        return out
    try:
        u = int([l for l in _rd("cpu.stat").splitlines() if l.startswith("usage_usec")][0].split()[1])
        t = time.time()
        out["cpu_pct"] = 0.0 if _last[0] is None else round((u - _last[0]) / ((t - _last[1]) * 1e6 * CPUS) * 100, 2)
        _last[0], _last[1] = u, t
        out["mem_used_mb"] = int(_rd("memory.current")) >> 20
        out["mem_peak_mb"] = int(_rd("memory.peak")) >> 20
    except Exception:
        pass
    return out

now = lambda: dt.datetime.now(dt.timezone.utc)

try: ip = urllib.request.urlopen("https://ifconfig.me/ip", timeout=5).read().decode()
except Exception: ip = None
col.insert_one({**base, "type": "meta", "ts": now(), "ip": ip, "cpus": CPUS, "cgroup": CG, "host_cpus": psutil.cpu_count(), "cap_mem": E("CAP_MEM"), "executor_cap": E("CAP_LABEL"),
                "mem_total_mb": psutil.virtual_memory().total >> 20,
                "cpu_model": cpu_model(), "py": platform.python_version(), "executor": E("EXECUTOR"), "build_mode": E("BUILD_MODE"), "cache_state": E("CACHE_STATE")})

open(os.path.join(E("RUNNER_TEMP", "/tmp"), "telemetry.ready"), "w").close()

def flush(buf):
    if buf:
        try: col.insert_many(buf)
        except Exception: pass
        buf.clear()

pd, pn, buf, last = psutil.disk_io_counters(), psutil.net_io_counters(), [], time.time()
psutil.cpu_percent()
while not os.path.exists(stop):
    time.sleep(INTERVAL)
    m, d, n = psutil.virtual_memory(), psutil.disk_io_counters(), psutil.net_io_counters()
    buf.append({**base, "type": "sample", "ts": now(),
        **cg_sample(psutil.cpu_percent(), m.used >> 20), "mem_pct": m.percent,
        "load1": psutil.getloadavg()[0], "procs": len(psutil.pids()),
        "disk_r_mb": (d.read_bytes - pd.read_bytes) / 2**20,
        "disk_w_mb": (d.write_bytes - pd.write_bytes) / 2**20,
        "net_rx_mb": (n.bytes_recv - pn.bytes_recv) / 2**20,
        "net_tx_mb": (n.bytes_sent - pn.bytes_sent) / 2**20})
    pd, pn = d, n
    if time.time() - last > 2: flush(buf); last = time.time()
flush(buf)
col.insert_one({**base, "type": "done", "ts": now()})
