#!/usr/bin/env python
"""Run tests with coverage report"""
import sys
import os
from pathlib import Path

# Add project root to path
root = Path(__file__).parent
sys.path.insert(0, str(root))

import pytest

if __name__ == "__main__":
    # Run pytest with coverage
    exit_code = pytest.main([
        "tests/",
        "-v",
        "--cov=src",
        "--cov-report=term-missing",
        "--cov-report=html",
        "--tb=short"
    ])
    
    print("\n" + "="*60)
    if exit_code == 0:
        print("All tests passed!")
    else:
        print(f"Tests completed with exit code: {exit_code}")
    print("Coverage report: htmlcov/index.html")
    print("="*60)
    
    sys.exit(exit_code)
