# Contributing to Future Quarrel Checker

Thank you for your interest in contributing to Future Quarrel Checker! This document provides guidelines for contributing to this project.

## Getting Started

1. Fork the repository
2. Create a new branch for your feature/fix
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## Development Setup

```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/future-quarrel-checker.git
cd future-quarrel-checker

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt  # If available

# Install pre-commit hooks
pip install pre-commit
pre-commit install
```

## Code Style

- Follow PEP 8 style guidelines
- Use type hints for all functions
- Write docstrings for all public functions
- Run linting before committing:
  ```bash
  ruff check src/
  ruff format src/
  ```

## Testing

```bash
# Run all tests
pytest -v

# Run tests with coverage
pytest --cov=src

# Run specific test file
pytest tests/test_models.py
```

## Pull Request Process

1. Update the README.md with details of changes if applicable
2. Update the CHANGELOG.md (if exists) with details of changes
3. The PR should have a title following conventional commit format
4. The PR description should reference any related issues
5. At least one maintainer review is required before merging

## Commit Messages

Use conventional commit format:

```
type: description

[optional body]

[optional footer]
```

Types:
- `feat`: A new feature
- `fix`: A bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, semicolons, etc.)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Dependency updates or tool changes

Examples:
- `feat: add LLM analysis mode`
- `fix: resolve missing field validation`
- `docs: update installation guide`
- `test: add unit tests for rule engine`

## Code Review

When reviewing PRs, check for:
- Code correctness and functionality
- Code style and consistency
- Test coverage
- Documentation updates
- Security considerations

## Questions?

Open an issue or contact the maintainers.