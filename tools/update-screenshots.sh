#!/usr/bin/env bash
# Put a folder of screenshots where the README and the in-app manual
# look for them.
#
#   tools/update-screenshots.sh ~/shots
#
# The folder should hold PNGs named exactly as listed below. Anything
# missing is left alone, so you can replace one picture without
# retaking the rest.

set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readme_dir="$here/docs/screenshots"
manual_dir="$here/tuckbox/assets/manual"

# Shown in both the README and the manual inside the app.
both=(
  library.png
  preferences.png
  editor.png
  command.png
  picker-search.png
  search-funnel.png
  packs.png
)
# Shown in the README only: a picture of the manual page itself.
readme_only=(manual.png)

src="${1:-}"
if [[ -z "$src" ]]; then
  echo "usage: tools/update-screenshots.sh <folder-of-pngs>" >&2
  exit 2
fi
if [[ ! -d "$src" ]]; then
  echo "no such folder: $src" >&2
  exit 2
fi

mkdir -p "$readme_dir" "$manual_dir"

copied=0
skipped=()

place() {
  local name="$1" to_manual="$2"
  local from="$src/$name"
  if [[ ! -f "$from" ]]; then
    skipped+=("$name")
    return
  fi
  cp -f "$from" "$readme_dir/$name"
  if [[ "$to_manual" == "yes" ]]; then
    cp -f "$from" "$manual_dir/$name"
    echo "  $name -> README + in-app manual"
  else
    echo "  $name -> README"
  fi
  copied=$((copied + 1))
}

echo "Updating screenshots from $src"
for name in "${both[@]}";        do place "$name" yes; done
for name in "${readme_only[@]}"; do place "$name" no;  done

echo
echo "$copied updated."
if (( ${#skipped[@]} )); then
  echo "Not found in $src, left as they were:"
  printf '  %s\n' "${skipped[@]}"
fi

# The manual reads its pictures from the installed package, so a new
# picture only shows up in the app after reinstalling.
echo
echo "Next: pip install --break-system-packages -e .   (so the app picks them up)"
