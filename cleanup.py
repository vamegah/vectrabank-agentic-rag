#!/usr/bin/env python3
"""Cleanup script to prepare VectraBank project for repository push"""
import os
import shutil
from pathlib import Path

# Files and directories to remove
CLEANUP_ITEMS = [
    # Environment files (keep .env.example)
    ".env",
    
    # Python cache
    "__pycache__",
    "*.pyc",
    "*.pyo",
    "*.pyd",
    ".Python",
    "*.so",
    
    # Virtual environments
    "venv/",
    "env/",
    ".venv/",
    
    # IDE
    ".vscode/",
    ".idea/",
    "*.swp",
    "*.swo",
    "*~",
    
    # OS
    ".DS_Store",
    "Thumbs.db",
    
    # Build artifacts
    "build/",
    "dist/",
    "*.egg-info/",
    ".eggs/",
    
    # Test artifacts
    ".pytest_cache/",
    ".coverage",
    "htmlcov/",
    ".tox/",
    
    # Logs
    "*.log",
    "logs/",
    
    # Temporary files
    "*.tmp",
    "*.temp",
    ".cache/",
]

# Duplicate/redundant documentation files to consolidate
REDUNDANT_DOCS = [
    "PROJECT_STATUS.md",
    "PROJECT_STATUS_UPDATED.md",
    "PHASE1_SUMMARY.md",
    "PHASE2_SUMMARY.md", 
    "PHASE3_SUMMARY.md",
]

def remove_pycache(root_dir):
    """Remove all __pycache__ directories"""
    count = 0
    for dirpath, dirnames, filenames in os.walk(root_dir):
        if "__pycache__" in dirnames:
            cache_path = Path(dirpath) / "__pycache__"
            shutil.rmtree(cache_path, ignore_errors=True)
            count += 1
    return count

def remove_pyc_files(root_dir):
    """Remove all .pyc files"""
    count = 0
    for dirpath, dirnames, filenames in os.walk(root_dir):
        for filename in filenames:
            if filename.endswith(('.pyc', '.pyo')):
                file_path = Path(dirpath) / filename
                file_path.unlink(missing_ok=True)
                count += 1
    return count

def remove_item(item_path):
    """Remove file or directory"""
    if item_path.is_file():
        item_path.unlink()
        return True
    elif item_path.is_dir():
        shutil.rmtree(item_path, ignore_errors=True)
        return True
    return False

def main():
    """Main cleanup function"""
    root = Path(__file__).parent
    print("VectraBank Project Cleanup")
    print("=" * 50)
    print(f"Root directory: {root}\n")
    
    removed_count = 0
    
    # Remove Python cache
    print("Removing Python cache files...")
    cache_count = remove_pycache(root)
    pyc_count = remove_pyc_files(root)
    print(f"  - Removed {cache_count} __pycache__ directories")
    print(f"  - Removed {pyc_count} .pyc files")
    removed_count += cache_count + pyc_count
    
    # Remove .env file
    env_file = root / ".env"
    if env_file.exists():
        env_file.unlink()
        print(f"\nRemoved: .env (keep .env.example)")
        removed_count += 1
    
    # Remove redundant documentation
    print("\nRemoving redundant documentation...")
    for doc in REDUNDANT_DOCS:
        doc_path = root / doc
        if doc_path.exists():
            doc_path.unlink()
            print(f"  - Removed: {doc}")
            removed_count += 1
    
    # Remove common artifacts
    print("\nRemoving build/test artifacts...")
    artifacts = [
        ".pytest_cache",
        ".coverage",
        "htmlcov",
        ".tox",
        "build",
        "dist",
    ]
    for artifact in artifacts:
        artifact_path = root / artifact
        if artifact_path.exists():
            if remove_item(artifact_path):
                print(f"  - Removed: {artifact}")
                removed_count += 1
    
    # Remove log files
    print("\nRemoving log files...")
    log_count = 0
    for log_file in root.rglob("*.log"):
        log_file.unlink()
        log_count += 1
    if log_count > 0:
        print(f"  - Removed {log_count} log files")
        removed_count += log_count
    
    # Summary
    print("\n" + "=" * 50)
    print(f"Cleanup complete! Removed {removed_count} items")
    print("\nProject is ready for repository push!")
    print("\nNext steps:")
    print("  1. Review .gitignore")
    print("  2. git add .")
    print("  3. git commit -m 'Initial commit: VectraBank Agentic RAG'")
    print("  4. git push origin main")

if __name__ == "__main__":
    main()
