# Contributing to Transcripter

Thank you for your interest in contributing! This document provides guidelines for contributions.

## Code of Conduct

- Be respectful and inclusive
- No harassment or discrimination
- Focus on technical merit
- Assume good intent

## How to Contribute

### Reporting Issues

1. **Search existing issues** before creating a new one
2. **Provide clear title** describing the problem
3. **Include details**:
   - Python version
   - OS and version
   - Steps to reproduce
   - Expected vs actual behavior
   - Error logs/tracebacks

### Suggesting Features

1. **Check existing discussions** first
2. **Describe use case** and benefits
3. **Provide examples** if possible
4. **Consider Phase roadmap** in README

### Code Contributions

#### Setup Development Environment

```bash
git clone https://github.com/your-username/transcripter.git
cd transcripter
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
pip install black isort flake8 mypy pylint pytest
```

#### Code Style

We use:
- **Black** for code formatting (line length: 100)
- **isort** for import sorting
- **Flake8** for linting
- **Type hints** for function signatures

```bash
# Format code
black transcripter/
isort transcripter/

# Check style
flake8 transcripter/ --max-line-length=100
mypy transcripter/ --ignore-missing-imports

# Lint
pylint transcripter/ --disable=all --enable=E,F
```

#### Running Tests

```bash
# Validation tests
python validate_phase2.py

# Functional tests
python test_phase2_functional.py

# With pytest
pytest transcripter/ --cov=transcripter
```

### Pull Request Process

1. **Fork** the repository
2. **Create feature branch**: `git checkout -b feature/your-feature`
3. **Make changes** with clear commits
4. **Add/update tests** for your changes
5. **Format code**: `black transcripter/ && isort transcripter/`
6. **Run tests**: `python validate_phase2.py && python test_phase2_functional.py`
7. **Push branch**: `git push origin feature/your-feature`
8. **Create PR** with clear description

#### PR Description Template

```markdown
## Description
Brief description of changes

## Related Issue
Fixes #123

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Enhancement
- [ ] Documentation
- [ ] Refactoring

## Testing
- [ ] Added new tests
- [ ] All tests passing
- [ ] Tested on Windows/macOS/Linux

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Comments added for complex logic
- [ ] Documentation updated
- [ ] No breaking changes
```

### Commit Message Guidelines

Use conventional commits format:

```
type(scope): subject

body (optional)

footer (optional)
```

**Types**:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Code style (formatting, missing semicolons, etc)
- `refactor`: Code refactoring
- `test`: Adding/updating tests
- `chore`: Build, dependencies, etc

**Examples**:
```
feat(gui): add dark mode toggle
fix(realtime): handle empty audio segments
docs(readme): add installation instructions
test(validation): add edge case tests
```

## Development Areas

### High Priority
- [ ] Bug fixes
- [ ] Test improvements
- [ ] Documentation
- [ ] Performance optimizations

### Medium Priority
- [ ] New Phase 2 features (theme improvements, settings enhancements)
- [ ] Code quality improvements
- [ ] Error handling improvements

### Lower Priority (Phase 3+)
- [ ] New features from roadmap
- [ ] Advanced features

## Testing Guidelines

### Coverage Requirements
- New features: minimum 80% coverage
- Bug fixes: add test for the bug
- Refactoring: existing tests must pass

### Test Organization
```
transcripter/
├── tests/
│   ├── test_stt.py
│   ├── test_capture.py
│   ├── test_pipeline.py
│   └── test_ui.py
```

### Test Naming
```python
def test_feature_when_condition_should_result():
    """Test description."""
    # Arrange
    # Act
    # Assert
```

## Documentation

### Code Documentation
- Docstrings for all public functions/classes
- Type hints for all parameters and returns
- Comments for complex logic

### Example
```python
def transcribe_segment(
    self,
    audio: np.ndarray,
    sample_rate: int = 16000,
) -> TranscriptionResult:
    """Transcribe audio segment with lower latency.
    
    Args:
        audio: Audio data as float32 NumPy array
        sample_rate: Sample rate in Hz (default: 16000)
    
    Returns:
        TranscriptionResult with segments and text
        
    Raises:
        ValueError: If audio is empty or invalid
    """
```

## Review Process

### What We Look For
- ✓ Solves the stated problem
- ✓ Follows code style guidelines
- ✓ Includes tests
- ✓ Documentation is updated
- ✓ No breaking changes (unless necessary)
- ✓ Performance considerations addressed
- ✓ Thread safety (where applicable)

### Review Turnaround
- Simple fixes: 1-2 days
- Features: 3-5 days
- Complex changes: 1+ week

## Questions?

- Check [Discussions](https://github.com/your-username/transcripter/discussions)
- Open an [Issue](https://github.com/your-username/transcripter/issues)
- Email: contribute@transcripter.local

## Thank You!

Your contributions help make Transcripter better for everyone!
