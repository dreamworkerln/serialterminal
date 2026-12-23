#!/usr/bin/env bash
set -euo pipefail

repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_dir"

build_only=false
if [[ ${1:-} == --build-only ]]; then
    if (($# != 1)); then
        printf 'Usage: %s --build-only\n' "$0" >&2
        exit 2
    fi
    build_only=true
fi

proxy_names=(http_proxy https_proxy ftp_proxy all_proxy HTTP_PROXY HTTPS_PROXY FTP_PROXY ALL_PROXY)
has_proxy=false
for name in "${proxy_names[@]}"; do
    if [[ -v $name && -n ${!name} ]]; then
        has_proxy=true
        break
    fi
done

route_state=build/ci-network-route
route=direct
if [[ $has_proxy == true ]]; then
    route=proxy
    if [[ -r $route_state ]] && IFS= read -r saved_route < "$route_state"; then
        case "$saved_route" in
            direct|proxy) route=$saved_route ;;
        esac
    fi
fi

probe_pypi() (
    if [[ $1 == direct ]]; then
        unset "${proxy_names[@]}"
    fi
    curl --disable --fail --silent --show-error --location --connect-timeout 10 --max-time 30 \
        --output /dev/null --write-out '%{http_connect}' https://pypi.org/simple/pip/
)

code=0
proxy_status=$(probe_pypi "$route") || code=$?
if ((code != 0)); then
    if [[ $has_proxy != true || ( $proxy_status != 000 && $proxy_status != 200 ) ]]; then
        exit "$code"
    fi
    case "$code" in
        5|6|7|28|52|55|56)
            if [[ $route == proxy ]]; then
                route=direct
            else
                route=proxy
            fi
            printf 'Сетевой сбой PyPI. Повтор с маршрутом %s.\n' "$route" >&2
            probe_pypi "$route" >/dev/null
            ;;
        *) exit "$code" ;;
    esac
fi

if [[ $route == direct ]]; then
    unset "${proxy_names[@]}"
fi

proxy_args=()
network_args=()
for name in "${proxy_names[@]}"; do
    if [[ ! -v $name || -z ${!name} ]]; then
        # Перекрываем значения по умолчанию из конфигурации Docker клиента.
        proxy_args+=(--build-arg "$name=")
        continue
    fi
    proxy_args+=(--build-arg "$name")

    proxy_address=${!name}
    proxy_address=${proxy_address#*://}
    proxy_address=${proxy_address%%/*}
    proxy_address=${proxy_address##*@}
    case "$proxy_address" in
        localhost|localhost:*|127.0.0.1|127.0.0.1:*|\[::1\]|\[::1\]:*)
            network_args=(--network=host) ;;
    esac
done
for name in no_proxy NO_PROXY; do
    if [[ -v $name && -n ${!name} ]]; then
        proxy_args+=(--build-arg "$name")
    else
        proxy_args+=(--build-arg "$name=")
    fi
done

image=serialterminal-ci:local
printf 'Сборка %s, маршрут %s.\n' "$image" "$route"
docker build --pull=false "${network_args[@]}" "${proxy_args[@]}" \
    --file ci/Dockerfile --tag "$image" \
    - < <(tar -cf - ci/Dockerfile pyproject.toml)

# Сохраняем маршрут после успешной сборки, независимо от результата тестов.
if mkdir -p "${route_state%/*}" && route_tmp=$(mktemp "$route_state.XXXXXX"); then
    if ! (printf '%s\n' "$route" > "$route_tmp" && mv -f -- "$route_tmp" "$route_state"); then
        rm -f -- "$route_tmp"
    fi
fi

if [[ $build_only == true ]]; then
    exit 0
fi

# setup-python может скачать Python при пустом кэше, но сервер кэша act работает на loopback.
no_proxy=${no_proxy:-${NO_PROXY:-}}
NO_PROXY=${NO_PROXY:-$no_proxy}
export no_proxy="${no_proxy:+$no_proxy,}localhost,127.0.0.1,::1"
export NO_PROXY="${NO_PROXY:+$NO_PROXY,}localhost,127.0.0.1,::1"
ci_env_dir=$(mktemp -d)
trap 'rm -rf -- "$ci_env_dir"' EXIT
# YAML принимает JSON. Так значения прокси не попадают в аргументы act.
(
    umask 077
    python3 - "${proxy_names[@]}" no_proxy NO_PROXY > "$ci_env_dir/proxy.yaml" <<'PY'
import json
import os
import sys

json.dump({name: os.environ.get(name, "") for name in sys.argv[1:]}, sys.stdout)
PY
)
act push -j test -W .github/workflows/ci.yml \
    -P "ubuntu-latest=$image" --pull=false --action-offline-mode \
    --network host --cache-server-addr 127.0.0.1 \
    --env-file "$ci_env_dir/proxy.yaml" \
    --env PIP_NO_INDEX=1 --env PIP_FIND_LINKS=/opt/st-ci/wheels "$@"
