#!/usr/bin/env bash
# Your AI Lawyer installer.
#
#   curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash
#
# What it does, in order:
#   1. checks for git, uv and Claude Code (offers to install uv; tells you how to get the others)
#   2. clones the repository into ~/your-ai-lawyer (or updates an existing clone)
#   3. downloads the Spanish laws (git submodule, under 1 GB)
#   4. installs the Python dependencies with uv
#   5. downloads the prebuilt search index, or tells you how to build it
#
# Settings (environment variables):
#   YAL_DIR=<path>         where to install            (default: ~/your-ai-lawyer)
#   YAL_BRANCH=<branch>    branch to check out         (default: main)
#   YAL_REPO=<url|path>    repository to clone         (default: the GitHub repository)
#   YAL_LAWS=skip          do not download the laws
#   YAL_INDEX=skip|build   skip the index, or build it locally (about 2 hours) instead of downloading
#
# Read it before running it: https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/install.sh

set -euo pipefail

REPO="${YAL_REPO:-https://github.com/arnabdeypolimi/your-ai-lawyer.git}"
DIR="${YAL_DIR:-$HOME/your-ai-lawyer}"
BRANCH="${YAL_BRANCH:-main}"
LAWS="${YAL_LAWS:-fetch}"
INDEX="${YAL_INDEX:-fetch}"

if [ -t 1 ]; then B=$'\033[1m'; R=$'\033[31m'; G=$'\033[32m'; Y=$'\033[33m'; D=$'\033[2m'; N=$'\033[0m'; else B=; R=; G=; Y=; D=; N=; fi
step() { printf '\n%s==>%s %s%s%s\n' "$B" "$N" "$B" "$1" "$N"; }
ok()   { printf '    %s✓%s %s\n' "$G" "$N" "$1"; }
warn() { printf '    %s!%s %s\n' "$Y" "$N" "$1"; }
die()  { printf '\n%sError:%s %s\n' "$R" "$N" "$1" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

# Ask a yes/no question on the terminal even when the script itself is piped from curl.
ask() {
  local answer=""
  if [ -r /dev/tty ]; then
    printf '    %s [Y/n] ' "$1" >/dev/tty
    read -r answer </dev/tty || answer="n"
  else
    return 1
  fi
  case "$answer" in ""|y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

printf '%sYour AI Lawyer%s · European law, cited to the article\n' "$B" "$N"
printf '%sInstalling into %s%s\n' "$D" "$DIR" "$N"

case "$(uname -s)" in
  Darwin|Linux) ;;
  *) die "Unsupported system $(uname -s). Use macOS, Linux, or Windows through WSL." ;;
esac

step "Checking requirements"
have git || die "git is not installed. Get it from https://git-scm.com/downloads and run this again."
ok "git $(git --version | awk '{print $3}')"

if ! have uv; then
  warn "uv (the Python package manager) is not installed."
  if ask "Install uv now with its official installer (https://astral.sh/uv)?"; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    have uv || die "uv was installed but is not on PATH. Open a new terminal and run this again."
  else
    die "uv is required. Install it from https://docs.astral.sh/uv/ and run this again."
  fi
fi
ok "uv $(uv --version | awk '{print $2}')"

if have claude; then
  ok "Claude Code found"
else
  warn "Claude Code is not installed. You need it to use the commands; install it from https://claude.com/claude-code"
fi

step "Getting the code"
if [ -d "$DIR/.git" ]; then
  git -C "$DIR" fetch --quiet origin
  current="$(git -C "$DIR" rev-parse --abbrev-ref HEAD)"
  if ! git -C "$DIR" diff --quiet || ! git -C "$DIR" diff --cached --quiet; then
    warn "$DIR has local changes; leaving the code as it is."
  elif [ "$current" != "$BRANCH" ]; then
    warn "$DIR is on branch $current, not $BRANCH; leaving it as it is. Set YAL_BRANCH=$current to update it."
  elif git -C "$DIR" pull --quiet --ff-only origin "$BRANCH"; then
    ok "Updated the existing copy in $DIR"
  else
    warn "Could not fast-forward $BRANCH; leaving the code as it is."
  fi
elif [ -e "$DIR" ]; then
  die "$DIR exists and is not a copy of Your AI Lawyer. Move it, or set YAL_DIR to another folder."
else
  git clone --quiet --branch "$BRANCH" "$REPO" "$DIR"
  ok "Cloned into $DIR"
fi
cd "$DIR"

step "Getting the laws"
if [ "$LAWS" = "skip" ]; then
  warn "Skipped (YAL_LAWS=skip). Later: git submodule update --init --recursive"
else
  printf '    %sSpanish national and regional law, under 1 GB. This can take a few minutes.%s\n' "$D" "$N"
  git submodule update --init --recursive
  ok "Laws in $DIR/legalize-es"
fi

step "Installing dependencies"
uv sync --quiet
ok "Python environment ready"

step "Search index"
if [ -d data/chroma ] && [ -n "$(ls -A data/chroma 2>/dev/null)" ]; then
  ok "An index already exists in data/chroma; keeping it"
  printf '    %sUpdating its keyword index (about 2 minutes).%s\n' "$D" "$N"
  if uv run python -m src.indexer.embed --keyword-only >/dev/null; then
    ok "Keyword index up to date"
  else
    warn "Could not build the keyword index. Later: uv run python -m src.indexer.embed --keyword-only"
  fi
elif [ "$INDEX" = "skip" ]; then
  warn "Skipped (YAL_INDEX=skip). Later: run /index inside Claude Code"
elif [ "$INDEX" = "build" ]; then
  printf '    %sBuilding the index from the laws. This takes about five hours.%s\n' "$D" "$N"
  uv run python -m src.indexer.embed --country es --raw-only
  ok "Index built"
else
  if uv run python -m src.indexer.fetch; then
    ok "Prebuilt index downloaded"
  else
    warn "No prebuilt index could be downloaded. Build it with /index inside Claude Code (about five hours),"
    warn "or build it now: cd \"$DIR\" && uv run python -m src.indexer.embed --country es --raw-only"
  fi
fi

printf '\n%s%sDone.%s Next:\n\n' "$G" "$B" "$N"
printf '    cd %s\n' "$DIR"
printf '    claude\n\n'
printf '  Then, inside Claude Code:\n\n'
printf '    /setup es client        %s# answer language, and plain language for non-lawyers%s\n' "$D" "$N"
printf '    /qa ¿Puede el casero quedarse la fianza?\n\n'
printf '  %sDocumentation: https://www.arnabdey.co/your-ai-lawyer/documentation/%s\n' "$D" "$N"
printf '  %sNot legal advice: check every answer against the official text.%s\n' "$D" "$N"
