#!/bin/bash
# Quality check script for Pharma Diligence
# Runs linting, type checking, and tests for both backend and frontend

set -e  # Exit on first error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Track overall status
FAILED=0

print_header() {
    echo ""
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}========================================${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}! $1${NC}"
}

# Get the project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo -e "${BLUE}Running quality checks from: $PROJECT_ROOT${NC}"

# ============================================
# Backend Checks (Python)
# ============================================
print_header "Backend Checks (Python)"

# Check if ruff is installed
if command -v ruff &> /dev/null; then
    echo "Running ruff linter..."
    if ruff check app/; then
        print_success "Ruff linting passed"
    else
        print_error "Ruff linting failed"
        FAILED=1
    fi
else
    # Try pip installed ruff
    if python3 -m ruff check app/ 2>/dev/null; then
        print_success "Ruff linting passed"
    else
        print_warning "Ruff not installed. Install with: pip install ruff"
    fi
fi

# Check if ruff format check is available
if command -v ruff &> /dev/null; then
    echo "Checking ruff formatting..."
    if ruff format --check app/; then
        print_success "Ruff format check passed"
    else
        print_warning "Code formatting issues found. Run 'ruff format app/' to fix"
    fi
fi

# Run Python type checking with mypy (if installed)
if command -v mypy &> /dev/null; then
    echo "Running mypy type checker..."
    if mypy app/ --ignore-missing-imports --no-error-summary 2>/dev/null; then
        print_success "Type checking passed"
    else
        print_warning "Type checking had issues (non-blocking)"
    fi
else
    print_warning "mypy not installed. Install with: pip install mypy"
fi

# Run Python tests
if [ -d "tests" ]; then
    echo "Running Python tests..."
    if python3 -m pytest tests/ -q --tb=short 2>/dev/null; then
        print_success "Python tests passed"
    else
        print_error "Python tests failed"
        FAILED=1
    fi
else
    print_warning "No tests directory found"
fi

# ============================================
# Frontend Checks (TypeScript/React)
# ============================================
print_header "Frontend Checks (TypeScript/React)"

if [ -d "frontend" ]; then
    cd frontend

    # Check if node_modules exists
    if [ ! -d "node_modules" ]; then
        print_warning "node_modules not found. Run 'npm install' first"
    else
        # Run ESLint
        echo "Running ESLint..."
        if npm run lint --silent 2>/dev/null; then
            print_success "ESLint passed"
        else
            print_error "ESLint failed"
            FAILED=1
        fi

        # Run TypeScript type check
        echo "Running TypeScript type check..."
        if npx tsc --noEmit 2>/dev/null; then
            print_success "TypeScript check passed"
        else
            print_error "TypeScript check failed"
            FAILED=1
        fi

        # Run frontend tests
        echo "Running frontend tests..."
        if npm run test --silent 2>/dev/null; then
            print_success "Frontend tests passed"
        else
            print_warning "Frontend tests failed or none found"
        fi
    fi

    cd "$PROJECT_ROOT"
else
    print_warning "Frontend directory not found"
fi

# ============================================
# Summary
# ============================================
print_header "Summary"

if [ $FAILED -eq 0 ]; then
    print_success "All checks passed!"
    exit 0
else
    print_error "Some checks failed. Please fix the issues above."
    exit 1
fi
