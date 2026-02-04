#!/bin/bash
# Setup script to install git hooks
# Run this after cloning the repository

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
HOOKS_DIR="$PROJECT_ROOT/.git/hooks"

echo "Setting up git hooks for Pharma Diligence..."

# Copy pre-commit hook
if [ -f "$SCRIPT_DIR/hooks/pre-commit" ]; then
    cp "$SCRIPT_DIR/hooks/pre-commit" "$HOOKS_DIR/pre-commit"
    chmod +x "$HOOKS_DIR/pre-commit"
    echo "✓ Pre-commit hook installed"
else
    echo "! Pre-commit hook source not found in scripts/hooks/"
fi

# Install Python dev dependencies
echo ""
echo "Installing Python dev dependencies..."
if command -v pip3 &> /dev/null; then
    pip3 install ruff mypy --quiet
    echo "✓ Installed ruff and mypy"
else
    echo "! pip3 not found, skipping Python dev dependencies"
fi

echo ""
echo "Setup complete! Git hooks are now active."
echo "Run './scripts/quality-check.sh' to manually run all checks."
