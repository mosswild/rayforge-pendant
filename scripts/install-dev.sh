#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

case "$(uname -s)" in
  Darwin)
    ADDONS_DIR="$HOME/Library/Application Support/rayforge/addons"
    ;;
  Linux)
    ADDONS_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/rayforge/addons"
    ;;
  *)
    echo "Unsupported OS for this shell script. On Windows, copy or symlink this folder into:"
    echo "  %APPDATA%\\rayforge\\addons\\rayforge-pendant"
    exit 1
    ;;
esac

TARGET="$ADDONS_DIR/rayforge-pendant"

if command -v npm >/dev/null 2>&1; then
  echo "==> Building Web Pendant frontend..."
  cd "$REPO_DIR/web"
  if [ ! -d node_modules ]; then
    npm install
  fi
  npm run build
else
  echo "==> npm not found; using prebuilt static bundle in rayforge_pendant/static/"
fi

echo "==> Symlinking addon into $TARGET..."
mkdir -p "$ADDONS_DIR"
ln -sfn "$REPO_DIR" "$TARGET"

echo ""
echo "Installed! Restart Rayforge and open:"
echo "  Tools -> Web Pendant & QR Code..."
echo "  Preferences -> Web Pendant"
