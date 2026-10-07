#!/bin/sh
# Пересобирает `cloudflare-realip.conf` из официальных списков диапазонов Cloudflare.
#
# Cloudflare меняет диапазоны редко, но меняет: устаревший список означает, что запросы с
# нового адреса CF пройдут realip мимо — в логах и троттлинге окажется IP Cloudflare вместо
# клиента (общий счётчик на всех, то есть отказ, а не дыра). Падает громко (§11): пустой ответ
# или строка, не похожая на CIDR, — ошибка, файл не перезаписывается.
set -eu

out="$(dirname "$0")/cloudflare-realip.conf"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

{
    echo "# Сгенерировано deploy/nginx/update-cloudflare-ips.sh $(date -u +%Y-%m-%d) из"
    echo "# https://www.cloudflare.com/ips-v4 и https://www.cloudflare.com/ips-v6 — руками не править."
    echo "# Доверять \`CF-Connecting-IP\` только от Cloudflare: от любого другого адреса заголовок"
    echo "# игнорируется, и подделать IP клиента прямым запросом на сервер нельзя."
    for family in v4 v6; do
        ranges="$(curl -fsS --max-time 15 "https://www.cloudflare.com/ips-$family")"
        [ -n "$ranges" ] || { echo "пустой список ips-$family" >&2; exit 1; }
        for cidr in $ranges; do
            echo "$cidr" | grep -Eq '^[0-9a-f:.]+/[0-9]+$' \
                || { echo "не CIDR в ips-$family: $cidr" >&2; exit 1; }
            echo "set_real_ip_from $cidr;"
        done
    done
    echo "real_ip_header CF-Connecting-IP;"
} > "$tmp"

# Дата в шапке меняется на каждом запуске — сравнивать без неё, чтобы не плодить в git дифы
# без изменения самих диапазонов.
if [ -f "$out" ] && [ "$(tail -n +2 "$tmp")" = "$(tail -n +2 "$out")" ]; then
    echo "диапазоны не изменились, $out не тронут"
    exit 0
fi
chmod 644 "$tmp"   # mktemp создаёт 600, а nginx в контейнере читает файл не от владельца
mv "$tmp" "$out"
trap - EXIT
echo "обновлён $out"
