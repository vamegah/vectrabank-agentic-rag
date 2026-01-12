#!/usr/bin/env python3
"""Initialize Git repository and prepare for first push"""
import subprocess
import sys
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run shell command and return output"""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error: {e.stderr}")
        return None

def main():
    """Initialize repository"""
    root = Path(__file__).parent
    
    print("VectraBank Repository Initialization")
    print("=" * 50)
    
    # Check if git is installed
    git_version = run_command("git --version")
    if not git_version:
        print("Error: Git is not installed")
        sys.exit(1)
    print(f"Git version: {git_version}")
    
    # Check if already initialized
    if (root / ".git").exists():
        print("\nRepository already initialized")
        response = input("Reinitialize? (y/n): ")
        if response.lower() != 'y':
            print("Aborted")
            sys.exit(0)
    
    # Initialize repository
    print("\nInitializing Git repository...")
    run_command("git init", cwd=root)
    print("Repository initialized")
    
    # Configure git (optional)
    print("\nConfigure Git user (optional):")
    name = input("Your name (press Enter to skip): ")
    email = input("Your email (press Enter to skip): ")
    
    if name:
        run_command(f'git config user.name "{name}"', cwd=root)
    if email:
        run_command(f'git config user.email "{email}"', cwd=root)
    
    # Add all files
    print("\nAdding files to repository...")
    run_command("git add .", cwd=root)
    
    # Show status
    print("\nRepository status:")
    status = run_command("git status --short", cwd=root)
    if status:
        lines = status.split('\n')
        print(f"Files to commit: {len(lines)}")
        if len(lines) <= 20:
            print(status)
        else:
            print('\n'.join(lines[:20]))
            print(f"... and {len(lines) - 20} more files")
    
    # Create initial commit
    print("\nCreating initial commit...")
    commit_msg = "Initial commit: VectraBank Agentic RAG System\n\n- Multi-agent architecture with Semantic Kernel\n- Azure AI services integration\n- Complete RAG pipeline\n- Comprehensive testing suite\n- Production deployment configurations"
    
    run_command(f'git commit -m "{commit_msg}"', cwd=root)
    print("Initial commit created")
    
    # Instructions for remote
    print("\n" + "=" * 50)
    print("Repository initialized successfully!")
    print("\nNext steps:")
    print("1. Create a repository on GitHub/Azure DevOps")
    print("2. Add remote:")
    print("   git remote add origin <repository-url>")
    print("3. Push to remote:")
    print("   git push -u origin main")
    print("\nOr use:")
    print("   git remote add origin https://github.com/yourusername/vectrabank-agentic-rag.git")
    print("   git branch -M main")
    print("   git push -u origin main")

if __name__ == "__main__":
    main()
