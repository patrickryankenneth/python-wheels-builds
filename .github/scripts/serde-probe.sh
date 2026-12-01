#!/bin/sh
set -eu
mkdir -p /tmp/serde-probe/src
cd /tmp/serde-probe

cat > Cargo.toml << 'INNER'
[package]
name = "serde-probe"
version = "0.1.0"
edition = "2021"

[dependencies]
serde = { version = "1", features = ["derive"] }
serde_json = "1"
INNER

cat > src/lib.rs << 'INNER'
use serde::{Serialize, Deserialize};

#[derive(Serialize, Deserialize, Debug)]
pub struct Probe { pub value: u32 }

pub fn roundtrip() -> bool {
    let p = Probe { value: 42 };
    let json = serde_json::to_string(&p).unwrap();
    let back: Probe = serde_json::from_str(&json).unwrap();
    back.value == 42
}
INNER

echo "== cold build (expect mostly cache misses) =="
cargo build --release
sccache --show-stats

echo "== clearing \$CARGO_TARGET_DIR, rebuilding (expect cache hits) =="
# $CARGO_TARGET_DIR is itself a bind-mount point (-v .../cargo-target:/cargo-target),
# so `rm -rf "$CARGO_TARGET_DIR"` fails with "Resource busy" - you can't unlink a
# directory that's an active mount. Empty its contents instead of removing it.
find "$CARGO_TARGET_DIR" -mindepth 1 -delete
cargo build --release

echo "-- stats after rebuild --"
sccache --show-stats

hits=$(sccache --show-stats | awk '/Cache hits/ { print $NF; exit }')
echo "cache hits after rebuild: ${hits:-0}"
if [ "${hits:-0}" -le 0 ]; then
  echo "sccache reported zero cache hits on rebuild - cache is not being reused" >&2
  exit 1
fi
