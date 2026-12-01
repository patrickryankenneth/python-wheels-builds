#!/bin/sh
set -eu
export PATH="$PATH:/opt/cargo/bin"
export RUSTC_WRAPPER=sccache SCCACHE_DIR=/sccache CARGO_INCREMENTAL=0
cd /work
if [ ! -d demo ]; then
  cargo new --bin demo -q
  (cd demo && cargo add serde serde_json regex rand clap -q)
fi
cd demo
rm -rf target
sccache --zero-stats >/dev/null
s=$(date +%s)
cargo build --release -q
e=$(date +%s)
echo "phase=$PHASE seconds=$((e-s))"
sccache --show-stats
