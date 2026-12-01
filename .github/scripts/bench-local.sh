#!/bin/bash
set -euo pipefail
# usage: bench-local.sh [iterations]   (MONGO_URI = writer uri, from the env file)
N="${1:-5}"
ROOT="$(git rev-parse --show-toplevel)"
IMG=ghcr.io/patrickryankenneth/pywheels-alpine-builder:latest
export RUN_KEY="local-$(date +%s)"
export GITHUB_REPOSITORY="local/python-wheels-builds" GITHUB_WORKFLOW="bench-local" GITHUB_JOB="serde"
export RUNNER_NAME="$(uname -n)" RUNNER_OS=Linux RUNNER_ARCH=X64 RUNNER_TEMP="$(mktemp -d)"
export EXECUTOR=podman-local BUILD_MODE=container CPUS=4 CAP_MEM=16g CAP_LABEL="cpuset-0-3,mem16g"
export SAMPLE_INTERVAL=0.25 CACHE_STATE=serde-cold-then-warm
rm -rf ~/bench && mkdir -p ~/bench/{sccache,cargo-target,registry}
podman rm -f bench >/dev/null 2>&1 || true
podman run -d --rm --name bench --cpuset-cpus=0-3 --memory=16g --memory-swap=16g \
  -v ~/bench/sccache:/sccache -v ~/bench/cargo-target:/cargo-target \
  -v ~/bench/registry:/opt/cargo/registry \
  -v "$ROOT/.github/scripts/serde-probe.sh:/serde-probe.sh:ro" \
  "$IMG" sleep infinity >/dev/null
trap 'podman stop -t 0 bench >/dev/null 2>&1 || true' EXIT
export CGROUP_PATH="$(cut -d: -f3 /proc/$(podman inspect -f '{{.State.Pid}}' bench)/cgroup)"
python3 "$ROOT/.github/scripts/sampler.py" >/dev/null 2>&1 &
SP=$!
for i in $(seq 1 "$N"); do
  phase=warm; [ "$i" = 1 ] && phase=cold
  python3 "$ROOT/.github/scripts/mark.py" "$phase-$i" start
  podman exec bench sh /serde-probe.sh >/dev/null
  python3 "$ROOT/.github/scripts/mark.py" "$phase-$i" end
done
touch "$RUNNER_TEMP/telemetry.stop"; wait "$SP"
echo "run: $RUN_KEY"
