#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
    printf 'Usage: %s path/to/connections.csv\n' "$0" >&2
    exit 1
fi

# The course generator produces unquoted, comma-separated scalar fields.
awk -F, '
NR == 1 {
    for (i = 1; i <= NF; i++) {
        gsub(/\r$/, "", $i)
        if ($i == "label") label = i
    }
    if (!label) { print "CSV has no label column" > "/dev/stderr"; exit 1 }
    next
}
NF {
    value = $label
    sub(/\r$/, "", value)
    counts[value]++
    rows++
}
END {
    if (!label) exit 1
    printf "Data rows: %d\n", rows
    for (value in counts) printf "%s: %d\n", value, counts[value]
}' "$1"
