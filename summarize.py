import os, sys, statistics as st
from pymongo import MongoClient
c = MongoClient(os.environ["MONGODB_URI"])["pipeline-telemetry"]["samples"]
run = sys.argv[1]
docs = list(c.find({"run": run}).sort("ts", 1))
meta = next(d for d in docs if d["type"] == "meta")
done = next((d for d in docs if d["type"] == "done"), None)
S = [d for d in docs if d["type"] == "sample"]
def pct(v, p):
    v = sorted(v); return v[min(len(v) - 1, round(p / 100 * (len(v) - 1)))]
def show(name, v):
    print(f"{name:12} mean {st.mean(v):8.2f}  p95 {pct(v,95):8.2f}  p99 {pct(v,99):8.2f}  peak {max(v):8.2f}")
print(meta["runner"], meta.get("cpu_model"), meta["cpus"], "cpus", meta["mem_total_mb"], "MB")
if done:
    print("sampler lifetime s:", round((done["ts"] - meta["ts"]).total_seconds(), 1))
for k in ("cpu_pct", "mem_used_mb", "disk_r_mb", "disk_w_mb", "net_rx_mb", "net_tx_mb"):
    show(k, [s[k] for s in S])
print("samples >=90% cpu:", round(100 * sum(s["cpu_pct"] >= 90 for s in S) / len(S)), "%")
hc = meta.get("host_cpus", meta["cpus"])
cs = sum(s["cpu_pct"] / 100 * hc * (b["ts"] - s["ts"]).total_seconds() for s, b in zip(S, S[1:]))
print("core-seconds (host-wide):", round(cs, 1))
