#!/usr/bin/env python
"""Test runner script for VectraBank"""
import sys
import pytest


def run_unit_tests():
    """Run unit tests"""
    print("\n" + "="*60)
    print("Running Unit Tests")
    print("="*60)
    return pytest.main([
        "tests/unit",
        "-v",
        "--tb=short",
        "--color=yes"
    ])


def run_integration_tests():
    """Run integration tests"""
    print("\n" + "="*60)
    print("Running Integration Tests")
    print("="*60)
    return pytest.main([
        "tests/integration",
        "-v",
        "--tb=short",
        "--color=yes"
    ])


def run_e2e_tests():
    """Run E2E tests"""
    print("\n" + "="*60)
    print("Running E2E Tests")
    print("="*60)
    return pytest.main([
        "tests/e2e",
        "-v",
        "--tb=short",
        "--color=yes"
    ])


def run_all_tests():
    """Run all tests"""
    print("\n" + "="*60)
    print("Running All Tests")
    print("="*60)
    return pytest.main([
        "tests",
        "-v",
        "--tb=short",
        "--color=yes",
        "--cov=src",
        "--cov-report=term-missing",
        "--cov-report=html"
    ])


def run_quick_tests():
    """Run quick smoke tests"""
    print("\n" + "="*60)
    print("Running Quick Smoke Tests")
    print("="*60)
    return pytest.main([
        "tests/unit/test_sk_agents.py::TestAccountPlugin",
        "tests/unit/test_azure_services.py::TestRedisCacheService",
        "-v",
        "--tb=short"
    ])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_type = sys.argv[1]
        if test_type == "unit":
            sys.exit(run_unit_tests())
        elif test_type == "integration":
            sys.exit(run_integration_tests())
        elif test_type == "e2e":
            sys.exit(run_e2e_tests())
        elif test_type == "quick":
            sys.exit(run_quick_tests())
        elif test_type == "all":
            sys.exit(run_all_tests())
        else:
            print(f"Unknown test type: {test_type}")
            print("Usage: python run_tests.py [unit|integration|e2e|quick|all]")
            sys.exit(1)
    else:
        # Default: run all tests
        sys.exit(run_all_tests())
