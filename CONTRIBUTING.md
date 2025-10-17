# Contributing to Grader Assignment System

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to the project.

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help create a welcoming environment for all contributors

## Getting Started

1. Fork the repository
2. Clone your fork locally
3. Create a new branch for your feature/fix
4. Make your changes
5. Test thoroughly
6. Submit a pull request

## Development Setup

See the [README.md](README.md) for detailed setup instructions.

## Coding Standards

### Python (Backend)

- **Style**: Follow PEP 8, enforced by `black` and `ruff`
- **Type Hints**: Required for all function signatures
- **Docstrings**: Google style for all public functions and classes
- **Testing**: Write tests for all new code (90%+ coverage target)

Example:
```python
def calculate_ranking_score(
    vunetid: str,
    course: str,
    semester: str
) -> float:
    """
    Calculate tiebreaker score for ranking students.

    Args:
        vunetid: Student's VUNetID
        course: Course number
        semester: Semester notation (e.g., "F25")

    Returns:
        Score value where higher is better

    Raises:
        ValueError: If student or course not found
    """
    pass
```

Run linters before committing:
```bash
black app/
ruff check app/
mypy app/
```

### TypeScript (Frontend)

- **Style**: Prettier for formatting, ESLint for linting
- **Types**: Use TypeScript strict mode, avoid `any`
- **Components**: Functional components with hooks
- **Testing**: React Testing Library for component tests

Example:
```typescript
interface StudentTableProps {
  semester: string;
  onStudentSelect?: (student: Student) => void;
}

export function StudentTable({
  semester,
  onStudentSelect
}: StudentTableProps) {
  // Implementation
}
```

Run checks before committing:
```bash
npm run lint
npm run type-check
npm test
```

## Testing Requirements

All contributions must include tests:

### Backend Tests
- **Unit tests** for business logic
- **Integration tests** for API workflows
- **Performance tests** if affecting critical paths
- Minimum 90% coverage for new code

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html
```

### Frontend Tests
- **Component tests** for UI components
- **Integration tests** for page flows
- Minimum 80% coverage for new code

```bash
npm test
```

## Pull Request Process

1. **Branch Naming**
   - Feature: `feature/description`
   - Bug fix: `fix/description`
   - Documentation: `docs/description`

2. **Commit Messages**
   - Use clear, descriptive messages
   - Start with verb in present tense
   - Example: "Add faculty ranking import validation"

3. **PR Description**
   - Describe what changes were made
   - Explain why the changes are needed
   - Reference any related issues
   - Include screenshots for UI changes

4. **Checklist**
   - [ ] Code follows style guidelines
   - [ ] Tests added/updated and passing
   - [ ] Documentation updated
   - [ ] No new warnings or errors
   - [ ] FERPA compliance considered

5. **Review Process**
   - At least one approval required
   - All CI checks must pass
   - Address all review comments

## FERPA Compliance

When working with student data:

- **Never commit actual student data** to the repository
- Use anonymized test data only
- Follow audit logging requirements
- Implement proper access controls
- Review [FERPA Security Guide](docs/07-ferpa-security.md)

## Documentation

Update documentation when:
- Adding new features
- Changing API endpoints
- Modifying database schema
- Changing configuration options

Documentation locations:
- API docs: `docs/03-api-specification.md`
- Database: `docs/02-database-schema.md`
- Algorithm: `docs/04-matching-algorithm.md`

## Issue Reporting

When reporting issues:

1. **Search existing issues** first
2. **Use issue templates** if available
3. **Provide details**:
   - Clear description
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment (OS, Python version, etc.)
   - Relevant logs or screenshots

## Feature Requests

For new features:

1. Check if it aligns with project goals
2. Describe the use case
3. Explain expected behavior
4. Consider impact on existing functionality
5. Discuss in an issue before implementing

## Questions?

- Create an issue for technical questions
- Review existing documentation in `/docs`
- Contact project maintainers

## Recognition

Contributors will be recognized in:
- Release notes
- Contributors section (if significant contribution)
- Git commit history

Thank you for contributing to make this system better!
