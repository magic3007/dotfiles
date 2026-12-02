#!/usr/bin/env bash
set -uo pipefail

row="$(jq -r '[
    (.cycle_mode // ""),
    (.model.display_name // .model.id // ""),
    (.model.effort // ""),
    (.session_id // ""),
    ((.terminal_width // 80) | floor)
] | @tsv | gsub("\t"; "\u001f")' 2>/dev/null)" || row=""

if [[ -z $row ]]; then
    printf 'agy\n'
    exit 0
fi

IFS=$'\x1f' read -r mode model effort sid width <<<"$row"

[[ $width =~ ^[0-9]+$ ]] && (( width > 0 )) || width=80

label=$model
if [[ -n $effort && ${label,,} != *" (${effort,,})" ]]; then
    label="${label} (${effort})"
fi

icon_mode=$'󰆍'
case "${mode,,}" in
    *plan*) icon_mode=$'󰙅' ;;
    *edit*) icon_mode=$'󰏫' ;;
    *auto*) icon_mode=$'󱐋' ;;
esac
icon_model=$''
icon_sid=$'󰘤'
sep=$'  '

render() {
    local id=$1
    local -a parts=()
    [[ -n $mode ]] && parts+=("${icon_mode} ${mode}")
    [[ -n $label ]] && parts+=("${icon_model} ${label}")
    parts+=("${icon_sid} ${id:--}")

    local out="" part
    for part in "${parts[@]}"; do
        [[ -n $out ]] && out+="$sep"
        out+="$part"
    done
    printf '%s' "$out"
}

line="$(render "$sid")"
if (( ${#line} > width )) && [[ -n $sid ]]; then
    line="$(render "${sid:0:8}")"
fi
if (( ${#line} > width )); then
    line="${line:0:$(( width - 1 ))}…"
fi

printf '%s\n' "$line"
exit 0
