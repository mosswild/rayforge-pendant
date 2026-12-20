#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ADDONS_DIR="$HOME/Library/Application Support/rayforge/addons"
TARGET="$ADDONS_DIR/rayforge-pendant"

echo "==> Building Web Pendant frontend..."
cd "$REPO_DIR/web"
if [ ! -d node_modules ]; then
  npm install
fi
npm run build

echo "==> Symlinking addon into $TARGET..."
mkdir -p "$ADDONS_DIR"
ln -sfn "$REPO_DIR" "$TARGET"

echo ""
echo "Installed! Restart Rayforge and open:"
echo "  Tools -> Web Pendant & QR Code..."
echo "  Preferences -> Web Pendant"
