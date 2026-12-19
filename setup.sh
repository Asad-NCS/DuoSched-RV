#!/usr/bin/env bash
# Prepare the pinned xv6 trees on Linux or WSL.
set -euo pipefail

benchmark=0
case "${1:-}" in
  "") ;;
  --benchmark) benchmark=1 ;;
  -h|--help)
    echo 'Usage: bash setup.sh [--benchmark]'
    echo 'Install missing dependencies, prepare all three kernels and build them.'
    echo '--benchmark also runs the experiments and quick regressions, rebuilding the guest filesystems.'
    exit 0 ;;
  *) echo "Unknown option: $1 (use --help)" >&2; exit 2 ;;
esac
if (( $# > 1 )); then
  echo 'Usage: bash setup.sh [--benchmark]' >&2
  exit 2
fi

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$root"
if [[ "$root" == *[[:space:]]* ]]; then
  echo 'xv6 requires a working path without spaces. Clone this repository inside your Linux home directory (cd ~) and run setup there.' >&2
  exit 1
fi
if [[ "$(uname -s)" != Linux ]]; then
  echo 'Use Linux or Ubuntu under WSL 2 to build the kernel.' >&2
  exit 1
fi

revision=fa2ddcb7ca87a77af579380a6eafd5aff163b44f
tools=(git make cc gcc python3 perl bc riscv64-linux-gnu-gcc riscv64-linux-gnu-objdump riscv64-linux-gnu-ld riscv64-linux-gnu-objcopy qemu-system-riscv64)
packages=(build-essential git python3 perl bc gcc-riscv64-linux-gnu binutils-riscv64-linux-gnu qemu-system-misc)
missing=()
for tool in "${tools[@]}"; do
  command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done

if (( ${#missing[@]} )); then
  printf 'Missing tools: %s\n' "${missing[*]}"
  if ! command -v apt-get >/dev/null 2>&1; then
    echo 'Install the missing tools with your Linux package manager, then rerun setup.' >&2
    exit 1
  fi
  admin=()
  if (( EUID != 0 )); then
    if ! command -v sudo >/dev/null 2>&1; then
      echo 'sudo is unavailable. Install the dependencies as an administrator, then rerun.' >&2
      exit 1
    fi
    admin=(sudo)
  fi
  "${admin[@]}" apt-get update
  "${admin[@]}" apt-get install -y "${packages[@]}"
  for tool in "${tools[@]}"; do
    command -v "$tool" >/dev/null 2>&1 || { echo "Still missing: $tool" >&2; exit 1; }
  done
fi

if [[ ! -e xv6-riscv ]]; then
  git clone --no-checkout https://github.com/mit-pdos/xv6-riscv.git xv6-riscv
  git -C xv6-riscv checkout --detach "$revision"
fi
if [[ ! -d xv6-riscv/.git && ! -f xv6-riscv/.git ]]; then
  echo 'Existing xv6-riscv directory is not a Git checkout. Move it aside and rerun setup.' >&2
  exit 1
fi
if [[ "$(git -C xv6-riscv rev-parse HEAD)" != "$revision" || -n "$(git -C xv6-riscv status --porcelain)" ]]; then
  echo "Existing xv6-riscv must be a clean checkout of $revision. Keep your changes by moving that folder aside, then rerun." >&2
  exit 1
fi

# Record the overlay used for a generated tree so later changes cannot be
# mistaken for a rebuild of newer kernel source.
overlay="$(sha256sum tools/prepare.py kernel/duo.h kernel/duopolicy.h kernel/duokernel.inc user/duotest.c | sha256sum | cut -d ' ' -f1)"
make test
for policy in stock strict budget; do
  tree="build/$policy"
  if [[ ! -e "$tree" ]]; then
    python3 tools/prepare.py xv6-riscv "$policy"
    printf '%s\n' "$overlay" > "$tree/.duo-overlay-id"
  else
    case "$policy" in strict) mode=0 ;; budget) mode=1 ;; stock) mode=2 ;; esac
    if [[ ! -f "$tree/DUO-BASE.txt" ]] ||
       [[ "$(cat "$tree/DUO-BASE.txt")" != "$revision" ]] ||
       ! grep -qx "#define DUO_MODE $mode" "$tree/kernel/proc.c"; then
      echo "Existing $tree does not match the expected base and policy. Move it aside and rerun setup." >&2
      exit 1
    fi
    if [[ -f "$tree/.duo-overlay-id" ]]; then
      if [[ "$(cat "$tree/.duo-overlay-id")" != "$overlay" ]]; then
        echo "The overlay changed since $tree was generated. Move the tree aside to preserve edits and rerun setup." >&2
        exit 1
      fi
    else
      echo "Reusing $tree from an earlier manual setup. To regenerate it from current source, move it aside first."
    fi
  fi

  if (( benchmark )); then
    python3 benchmark.py "$policy" --regression
  else
    make -C "$tree" -s -j2 kernel/kernel fs.img
  fi
done

if (( benchmark )); then
  python3 compare.py build/strict.log build/budget.log --stock build/stock.log
  echo 'Open build/comparison.html to view your measured results.'
fi
echo 'Setup complete. To boot the strict scheduler: make -C build/strict qemu CPUS=1'
echo 'Inside xv6 run duotest mix, then exit QEMU with Ctrl+A followed by X.'
echo 'Use build/budget or build/stock in the boot command to compare policies.'
