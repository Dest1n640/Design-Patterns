#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || -z $1 ]]; then
    echo "Использование: $0 ID_НОМЕНКЛАТУРЫ" >&2
    exit 2
fi

base_url=${BASE_URL:-http://127.0.0.1:8080}
id=$(python3 -c 'from urllib.parse import quote; import sys; print(quote(sys.argv[1], safe=""))' "$1")
scripts_dir=$(dirname "$0")

echo 'Рецепты до удаления'
"$scripts_dir/list.sh"
echo "Удаление номенклатуры $1"
curl -fsS --path-as-is -X DELETE -w 'HTTP %{http_code}\n' "${base_url%/}/entities/nomenclature/$id"
echo 'Рецепты после удаления'
"$scripts_dir/list.sh"
