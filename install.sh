#!/bin/bash
# Installs the shell-model interface with KSHELL and BIGSTICK on macOS or Linux.
# On Windows, install.ps1 prepares the tools and then calls this script to build the codes.
# Everything goes into this one folder. No administrator password, and no change to
# existing compilers, Python, Homebrew, conda or shell start-up files.
# Options: --no-start (do not open the interface afterwards)
set -euo pipefail

REPO=Rooitier/shell-model-calculations
MAMBA=2.10.0-1
KSHELL_URL='https://drive.google.com/uc?export=download&id=1tDyBJQwxNH8zYedGDbo0-nVB9Fh7QNDY'   # the link on the official KSHELL page
KSHELL_SHA=30672ab33b8d9da81e8aba617f3f0af715b30e627715dafe804427b2f653f7d8
KSHELL_PAGE=https://sites.google.com/alumni.tsukuba.ac.jp/kshell-nuclear/d
BIG_COMMIT=63e16b5472f22dd6135ebe2bae7dae79cd50e849

say()  { printf '\n==> %s\n' "$*"; }
die()  { printf '\nThe installation stopped: %s\n' "$*" >&2; exit 1; }
get()  { if command -v curl >/dev/null; then curl -fsSL --retry 3 -o "$2" "$1"; else wget -q -O "$2" "$1"; fi; }
sum()  { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

apple_tools() {     # Apple's command line tools hold the system files every Mac compiler needs
  xcode-select -p >/dev/null 2>&1 && xcrun --show-sdk-path >/dev/null 2>&1 && return
  say "Your Mac needs Apple's free Command Line Tools. Press Install in the window that opens."
  echo "    This script continues by itself when Apple's installer has finished."
  xcode-select --install >/dev/null 2>&1 || true
  local n=0
  until xcode-select -p >/dev/null 2>&1 && xcrun --show-sdk-path >/dev/null 2>&1; do
    sleep 10; n=$((n+1)); [ $n -lt 720 ] || die "Apple's Command Line Tools were not installed. Run this again to retry."
  done
}

build_kshell() {
  local d x; d="$(mktemp -d "${TOOLS:?}/kshell.XXXXXX")"
  if [ -f "$HERE/kshell.tar.gz" ]; then cp "$HERE/kshell.tar.gz" "$d/k.tgz"
  else
    for x in 5 20 60 0; do        # the download page sometimes answers with a message instead of the file
      get "$KSHELL_URL" "$d/k.tgz" || true
      if [ -s "$d/k.tgz" ] && [ "$(sum "$d/k.tgz")" = "$KSHELL_SHA" ]; then break; fi
      echo "KSHELL download attempt failed: $(head -c 200 "$d/k.tgz" 2>/dev/null | tr -cd '[:print:]')"; sleep $x
    done
  fi
  if [ ! -s "$d/k.tgz" ] || [ "$(sum "$d/k.tgz")" != "$KSHELL_SHA" ]; then
    echo "KSHELL ver.4 could not be downloaded, or the file has changed. Download 'KSHELL ver.4' from"
    echo "$KSHELL_PAGE, save it as $HERE/kshell.tar.gz and run this again."
    return 1
  fi
  mkdir "$d/x"; tar -xzf "$d/k.tgz" -C "$d/x" --strip-components 1
  sed 's/ -static / /' "$d/x/src/Makefile" > "$d/m"; cp "$d/m" "$d/x/src/Makefile"
  mkdir -p "$d/x/bin"
  make -C "$d/x/src" FC=gfortran FFLAGS="-O3 -fopenmp -fallow-argument-mismatch" LIBS="$LINK -lopenblas -lm" || return 1
  [ -x "$d/x/bin/kshell.exe" ] && [ -x "$d/x/bin/transit.exe" ] || return 1
  touch "$d/x/.from-installer"; mv "$d/x" "$HERE/kshell"
}

build_bigstick() {
  local d; d="$(mktemp -d "${TOOLS:?}/bigstick.XXXXXX")"
  get "https://github.com/cwjsdsu/BigstickPublick/archive/$BIG_COMMIT.tar.gz" "$d/b.tgz" || return 1
  mkdir "$d/x"; tar -xzf "$d/b.tgz" -C "$d/x" --strip-components 1
  mkdir -p "$d/x/bin"
  make -C "$d/x/make" gfortran-openmp LFLAGS_all="\"$LINK\"" || return 1
  [ -x "$d/x/bin/bigstick-openmp.x" ] || return 1
  touch "$d/x/.from-installer"; mv "$d/x" "$HERE/bigstick"
}

menu_entry() {      # Linux: an icon in the applications menu
  local a="$HOME/.local/share/applications"; mkdir -p "$a"
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Shell Model Calculations' \
    'Comment=Nuclear shell model with KSHELL and BIGSTICK' "Exec=/bin/bash \"$HERE/Start Shell Model.command\"" \
    'Terminal=true' 'Categories=Science;Physics;' > "$a/shell-model-calculations.desktop"
}

main() {
  local start=1 os cpu want x
  for x in "$@"; do case "$x" in --no-start) start=0;; *) die "unknown option $x";; esac; done
  [ "$(id -u)" != 0 ] || [ -n "${CI:-}" ] || die "please run this as your normal user, without sudo."
  command -v curl >/dev/null || command -v wget >/dev/null || die "curl or wget is needed. On Ubuntu or Debian: sudo apt install curl"
  for x in tar gzip; do command -v $x >/dev/null || die "$x is needed."; done

  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64)  cpu=osx-arm64;     want=488515013ecdeb3756bb81439a58d612866abecd0b3f3bbbc69de5e31a04efff;;
    Darwin-x86_64) cpu=osx-64;        want=0d6a447ffb45a422089b10da0ee284a975e3c511e8445d561ce527626c542324;;
    Linux-x86_64)  cpu=linux-64;      want=73ffc9f5294c552c6abf3c647a014e3076a19e6dccd01286302e923a1cba9d1d;;
    Linux-aarch64) cpu=linux-aarch64; want=5f052d6b83c48b49cadd4a1819600835e8d9d33052879a9b68c9880de90e4b07;;
    MSYS*|MINGW*|CYGWIN*) cpu=win-64; want=''; [ -n "${SHELL_MODEL_WINDOWS:-}" ] || die "on Windows, use 'Install on Windows.bat'.";;
    *) die "this works on macOS, Linux and Windows only.";;
  esac
  os=${cpu%%-*}

  # Started from a download of the repository, or from the one-line command?
  HERE=''
  if [ -n "${BASH_SOURCE[0]:-}" ]; then HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; fi
  if [ -z "$HERE" ] || [ ! -f "$HERE/interface/server.py" ]; then
    HERE="${SHELL_MODEL_DIR:-$HOME/shell-model-calculations}"
    if [ -e "$HERE" ] && [ ! -f "$HERE/interface/server.py" ] && [ -n "$(ls -A "$HERE")" ]; then die "$HERE already exists and holds something else."; fi
    say "Downloading the interface to $HERE"
    mkdir -p "$HERE"; HERE="$(cd "$HERE" && pwd)"
    get "https://github.com/$REPO/archive/refs/heads/main.tar.gz" "$HERE/.new.tgz"
    tar -xzf "$HERE/.new.tgz" -C "$HERE" --strip-components 1; rm -f "$HERE/.new.tgz"
  fi
  [ $os = win ] || case "$HERE" in *[[:space:]]*|*[\"\'\$\`\\]*) die "the folder path '$HERE' has a space or quote in it, which the compilers cannot handle. Move the folder, for example to your home folder, and run this again.";; esac
  TOOLS="$HERE/tools"; ENV="$TOOLS/env"; LINK="-L$ENV/lib -Wl,-rpath,$ENV/lib"; LOGS="$TOOLS/logs"; PYTHON="$ENV/bin/python3"
  if [ $os = win ]; then     # relative, so that spaces in the path do no harm; Windows finds the libraries through PATH
    LINK="-L../../../env/Library/lib -Wl,--stack,268435456"; PYTHON="$ENV/python.exe"
    export PATH="$ENV/Library/bin:$PATH"      # given here because bash reads Windows' own spelling of it as /bin
  fi

  # Built programs remember where their libraries are, so a moved folder is built again. Only
  # folders this installer made are replaced. Calculations (interface/runs) are never touched.
  if [ $os != win ] && [ -f "$TOOLS/installed-in" ] && [ "$(cat "$TOOLS/installed-in")" != "$HERE" ]; then
    say "This folder was moved, so the programs are built again"
    for x in kshell bigstick; do if [ -f "$HERE/$x/.from-installer" ]; then rm -rf "${HERE:?}/${x:?}"; fi; done
    rm -rf "${HERE:?}/tools"
  fi
  mkdir -p "$LOGS"; echo "$HERE" > "$TOOLS/installed-in"

  # Keep settings of other installations out of this one
  for x in ${!CONDA_@} ${!MAMBA_@} LD_LIBRARY_PATH DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH LIBRARY_PATH CPATH FC F77 F90 \
           FFLAGS LDFLAGS LIBS MAKEFLAGS PYTHONPATH PYTHONHOME GCC_EXEC_PREFIX COMPILER_PATH SDKROOT; do unset "$x"; done

  if [ $os = osx ]; then apple_tools; SDKROOT="$(xcrun --show-sdk-path)"; export SDKROOT; fi

  if [ ! -f "$ENV/.ready" ]; then
    say "Downloading a private compiler, OpenBLAS and Python (a few minutes on a normal connection)"
    get "https://github.com/mamba-org/micromamba-releases/releases/download/$MAMBA/micromamba-$cpu" "$TOOLS/micromamba" || die "no connection to github.com."
    [ "$(sum "$TOOLS/micromamba")" = "$want" ] || die "the package downloader does not match its published checksum."
    chmod +x "$TOOLS/micromamba"; mkdir -p "$TOOLS/home"
    # a private HOME, so that nothing is written to ~/.conda or ~/.mamba
    HOME="$TOOLS/home" "$TOOLS/micromamba" create -y --no-rc -r "$TOOLS/mamba" -p "$ENV" --override-channels -c conda-forge \
      gfortran openblas make python=3.12 > "$LOGS/packages.log" 2>&1 || { tail -20 "$LOGS/packages.log"; die "the compiler could not be downloaded. Details: $LOGS/packages.log"; }
    rm -rf "${TOOLS:?}/mamba" "${TOOLS:?}/home"; touch "$ENV/.ready"
  fi
  if [ $os != win ]; then export PATH="$ENV/bin:/usr/bin:/bin:/usr/sbin:/sbin"; fi

  say "Downloading and building KSHELL and BIGSTICK from their official sources (a few minutes)"
  local k='' b='' bad=''
  if [ ! -x "$HERE/kshell/bin/kshell.exe" ]; then
    [ ! -e "$HERE/kshell" ] || die "$HERE/kshell exists but is not complete. Move it away and run this again."
    build_kshell > "$LOGS/kshell.log" 2>&1 & k=$!; fi
  if [ ! -x "$HERE/bigstick/bin/bigstick-openmp.x" ]; then
    [ ! -e "$HERE/bigstick" ] || die "$HERE/bigstick exists but is not complete. Move it away and run this again."
    build_bigstick > "$LOGS/bigstick.log" 2>&1 & b=$!; fi
  if [ -n "$k" ]; then wait "$k" || { tail -15 "$LOGS/kshell.log"; bad="KSHELL was not built (details: $LOGS/kshell.log)."; }; fi
  if [ -n "$b" ]; then wait "$b" || { tail -15 "$LOGS/bigstick.log"; bad="$bad BIGSTICK was not built (details: $LOGS/bigstick.log)."; }; fi
  rm -rf "${TOOLS:?}"/kshell.?????? "${TOOLS:?}"/bigstick.??????
  [ -z "$bad" ] || die "$bad"

  say "Testing both codes on 20Ne"
  "$PYTHON" "$HERE/interface/check.py" || die "the test calculation failed or gave a wrong result."
  if [ $os = linux ]; then menu_entry; fi

  say "Installed in $HERE"
  if [ $os = win ]; then return; fi
  if [ $os = osx ]; then echo "    Next time, double-click 'Start Shell Model.command' in that folder."
  else echo "    Next time, open 'Shell Model Calculations' from your applications menu."; fi
  if [ $start = 1 ]; then exec /bin/bash "$HERE/Start Shell Model.command"; fi
}

main "$@"
