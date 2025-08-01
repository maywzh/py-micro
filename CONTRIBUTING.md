# Contributing to py-micro

We love your input! We want to make contributing to py-micro as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features
- Becoming a maintainer

## Development Process

We use GitHub to host code, to track issues and feature requests, as well as accept pull requests.

## Pull Requests

Pull requests are the best way to propose changes to the codebase. We actively welcome your pull requests:

1. Fork the repo and create your branch from `main`.
2. If you've added code that should be tested, add tests.
3. If you've changed APIs, update the documentation.
4. Ensure the test suite passes.
5. Make sure your code lints.
6. Issue that pull request!

## Development Setup

### Prerequisites

- Python 3.9 or higher
- Git
- Docker (optional, for integration tests)

### Setting Up Development Environment

1. **Clone the repository**
   ```bash
   git clone https://github.com/your-org/py-micro.git
   cd py-micro
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install development dependencies**
   ```bash
   make install-dev
   # or
   pip install -e ".[dev,all]"
   ```

4. **Set up pre-commit hooks**
   ```bash
   pre-commit install
   ```

5. **Verify installation**
   ```bash
   make test
   ```

### Development Workflow

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Write code following our style guidelines
   - Add tests for new functionality
   - Update documentation as needed

3. **Run tests and checks**
   ```bash
   make check  # Runs format-check, lint, and test
   ```

4. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat: add your feature description"
   ```

5. **Push and create a pull request**
   ```bash
   git push origin feature/your-feature-name
   ```

## Code Style

### Python Code Style

We use several tools to maintain code quality:

- **Black** for code formatting
- **isort** for import sorting
- **flake8** for linting
- **mypy** for type checking

### Formatting

```bash
# Format code
make format

# Check formatting
make format-check
```

### Linting

```bash
# Run all linting checks
make lint
```

### Type Checking

We use type hints throughout the codebase. Make sure to:

- Add type hints to all function signatures
- Use proper return type annotations
- Import types from `typing` module when needed

```python
from typing import Optional, List, Dict, Any

async def example_function(param: str, optional_param: Optional[int] = None) -> Dict[str, Any]:
    """Example function with proper type hints."""
    return {"result": param}
```

## Testing

### Running Tests

```bash
# Run all tests
make test

# Run tests with coverage
make test-cov

# Run integration tests (requires Docker services)
make test-integration
```

### Writing Tests

- Use `pytest` for all tests
- Write both unit tests and integration tests
- Aim for high test coverage (>90%)
- Use descriptive test names

```python
import pytest
from py_micro import Service

@pytest.mark.asyncio
async def test_service_creation_with_valid_name():
    """Test that a service can be created with a valid name."""
    service = Service(name="test-service")
    assert service.name == "test-service"

@pytest.mark.integration
async def test_service_registration_with_consul():
    """Integration test for service registration with Consul."""
    # Integration test code here
    pass
```

### Test Organization

```
tests/
├── unit/                 # Unit tests
│   ├── test_service.py
│   ├── test_client.py
│   └── ...
├── integration/          # Integration tests
│   ├── test_consul.py
│   ├── test_nats.py
│   └── ...
├── benchmark/            # Performance tests
│   └── test_performance.py
└── conftest.py          # Pytest configuration
```

## Documentation

### Writing Documentation

- Use clear, concise language
- Include code examples
- Update docstrings for all public APIs
- Follow Google-style docstrings

```python
def example_function(param1: str, param2: int) -> bool:
    """Example function with proper docstring.
    
    Args:
        param1: Description of the first parameter.
        param2: Description of the second parameter.
        
    Returns:
        Description of the return value.
        
    Raises:
        ValueError: When param2 is negative.
        
    Example:
        >>> result = example_function("hello", 42)
        >>> print(result)
        True
    """
    if param2 < 0:
        raise ValueError("param2 must be non-negative")
    return len(param1) > param2
```

### Building Documentation

```bash
# Build documentation
make docs

# Serve documentation locally
make serve-docs
```

## Commit Message Guidelines

We follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Types

- `feat`: A new feature
- `fix`: A bug fix
- `docs`: Documentation only changes
- `style`: Changes that do not affect the meaning of the code
- `refactor`: A code change that neither fixes a bug nor adds a feature
- `perf`: A code change that improves performance
- `test`: Adding missing tests or correcting existing tests
- `chore`: Changes to the build process or auxiliary tools

### Examples

```
feat(client): add gRPC client implementation

fix(registry): handle consul connection errors gracefully

docs: update getting started guide

test(broker): add integration tests for NATS broker
```

## Issue Reporting

### Bug Reports

Great bug reports tend to have:

- A quick summary and/or background
- Steps to reproduce
  - Be specific!
  - Give sample code if you can
- What you expected would happen
- What actually happens
- Notes (possibly including why you think this might be happening, or stuff you tried that didn't work)

### Feature Requests

We welcome feature requests! Please:

- Explain the motivation for the feature
- Describe the proposed API or behavior
- Consider backward compatibility
- Provide examples of how it would be used

## Code Review Process

### For Contributors

1. Ensure your PR passes all checks
2. Write a clear PR description
3. Respond to review feedback promptly
4. Keep PRs focused and reasonably sized

### For Reviewers

1. Be constructive and respectful
2. Focus on code quality, not personal preferences
3. Suggest improvements with examples
4. Approve when ready, request changes when needed

## Release Process

### Versioning

We use [Semantic Versioning](https://semver.org/):

- **MAJOR**: Incompatible API changes
- **MINOR**: Backward-compatible functionality additions
- **PATCH**: Backward-compatible bug fixes

### Release Checklist

1. Update version in `setup.py`
2. Update `CHANGELOG.md`
3. Create release PR
4. Tag release after merge
5. GitHub Actions will handle publishing

## Community Guidelines

### Code of Conduct

This project adheres to a code of conduct. By participating, you are expected to uphold this code.

### Communication

- **GitHub Issues**: Bug reports, feature requests
- **GitHub Discussions**: General questions, ideas
- **Pull Requests**: Code contributions

### Getting Help

- Check existing issues and documentation first
- Use GitHub Discussions for questions
- Be patient and respectful

## Recognition

Contributors will be recognized in:

- `CONTRIBUTORS.md` file
- Release notes
- GitHub contributors page

## Development Tips

### Useful Commands

```bash
# Start development services
make start-services

# Stop development services
make stop-services

# Run example
make example

# Profile performance
make profile

# Clean build artifacts
make clean
```

### IDE Setup

#### VS Code

Recommended extensions:
- Python
- Pylance
- Black Formatter
- isort
- GitLens

#### PyCharm

Recommended settings:
- Enable type checking
- Configure Black as external tool
- Set up pytest as test runner

### Debugging

```python
# Use logging for debugging
import logging
logging.basicConfig(level=logging.DEBUG)

# Use pdb for interactive debugging
import pdb; pdb.set_trace()

# Use pytest debugging
pytest --pdb tests/test_example.py
```

### Performance Considerations

- Use async/await properly
- Avoid blocking operations in async code
- Profile before optimizing
- Consider memory usage

## License

By contributing, you agree that your contributions will be licensed under the same license as the project (MIT License).

## Questions?

Don't hesitate to ask questions! We're here to help:

- Open a GitHub Discussion
- Comment on relevant issues
- Reach out to maintainers

Thank you for contributing to py-micro! 🚀