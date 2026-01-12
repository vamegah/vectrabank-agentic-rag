# Pre-Push Checklist

## Before Pushing to Repository

### 1. Security & Credentials ✓
- [ ] Remove all `.env` files (keep `.env.example`)
- [ ] Verify no API keys in code
- [ ] Verify no passwords in code
- [ ] Verify no connection strings in code
- [ ] Check for Azure credentials
- [ ] Review all YAML/JSON config files
- [ ] Scan with git-secrets or gitleaks

### 2. Code Quality ✓
- [ ] Remove all `__pycache__` directories
- [ ] Remove all `.pyc` files
- [ ] Remove debug print statements
- [ ] Remove commented-out code blocks
- [ ] Fix all linting errors
- [ ] Format code consistently
- [ ] Remove unused imports

### 3. Documentation ✓
- [ ] Update README.md with accurate info
- [ ] Remove redundant documentation files
- [ ] Verify all links work
- [ ] Update version numbers
- [ ] Add/update LICENSE file
- [ ] Review CONTRIBUTING.md
- [ ] Update API documentation

### 4. Testing ✓
- [ ] All tests passing
- [ ] Remove test artifacts (.pytest_cache, .coverage)
- [ ] Remove test data files
- [ ] Verify test configuration

### 5. Build Artifacts ✓
- [ ] Remove `build/` directory
- [ ] Remove `dist/` directory
- [ ] Remove `.eggs/` directory
- [ ] Remove `*.egg-info/` directories
- [ ] Remove compiled files

### 6. Dependencies ✓
- [ ] Update requirements.txt
- [ ] Remove unused dependencies
- [ ] Pin critical versions
- [ ] Update requirements-dev.txt
- [ ] Update requirements-test.txt

### 7. Configuration ✓
- [ ] Review .gitignore completeness
- [ ] Verify .dockerignore
- [ ] Check CI/CD configurations
- [ ] Review Kubernetes manifests
- [ ] Check Docker configurations

### 8. Data & Logs ✓
- [ ] Remove log files (*.log)
- [ ] Remove temporary files
- [ ] Remove large data files
- [ ] Remove database files
- [ ] Add .gitkeep to empty directories

### 9. Repository Setup ✓
- [ ] Initialize git repository
- [ ] Set up .gitignore
- [ ] Create initial commit
- [ ] Set up remote repository
- [ ] Configure branch protection
- [ ] Set up GitHub Actions/Azure Pipelines

### 10. Final Review ✓
- [ ] Run cleanup script
- [ ] Review git status
- [ ] Check file sizes
- [ ] Verify directory structure
- [ ] Test clone in fresh directory
- [ ] Review commit history

## Cleanup Commands

```bash
# Run cleanup script
python cleanup.py

# Check git status
git status

# Review what will be committed
git add --dry-run .

# Check for large files
find . -type f -size +10M

# Check for secrets
git secrets --scan

# Verify .gitignore
git check-ignore -v *
```

## Repository Initialization

```bash
# Initialize repository
git init

# Add all files
git add .

# Create initial commit
git commit -m "Initial commit: VectraBank Agentic RAG System"

# Add remote
git remote add origin <repository-url>

# Push to remote
git push -u origin main
```

## Post-Push Verification

- [ ] Clone repository in new location
- [ ] Verify all files present
- [ ] Check .env.example exists
- [ ] Verify documentation renders correctly
- [ ] Test installation from scratch
- [ ] Verify CI/CD pipelines trigger
- [ ] Check repository settings
- [ ] Set up branch protection rules

## Notes

- **Never commit**: API keys, passwords, connection strings, certificates
- **Always commit**: .env.example, documentation, tests, configuration templates
- **Review carefully**: Configuration files, scripts, infrastructure code

## Cleanup Script

Run the automated cleanup script:

```bash
python cleanup.py
```

This will:
- Remove Python cache files
- Remove .env file
- Remove redundant documentation
- Remove build/test artifacts
- Remove log files
- Prepare project for push

## Final Check

Before pushing, verify:
1. No sensitive data in repository
2. All tests pass
3. Documentation is complete
4. .gitignore is comprehensive
5. Repository is clean and organized
