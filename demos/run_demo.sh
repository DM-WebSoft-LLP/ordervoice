#!/usr/bin/env bash
# Runs the zero-key OrderVoice demo. Needs only Python 3.9+.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m ordervoice demo
