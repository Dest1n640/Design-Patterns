#!/usr/bin/env bash
set -euo pipefail

base_url=${BASE_URL:-http://127.0.0.1:8080}
curl -fsS "${base_url%/}/entities/technological_maps" | python3 -m json.tool --no-ensure-ascii
