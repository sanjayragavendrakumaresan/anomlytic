# Contributing

1. Create a virtual environment and install pip install -e ".[dev]".
2. Add tests for behaviour changes and edge cases.
3. Run pytest and ruff check . before opening a pull request.
4. Keep detector output explainable; do not describe correlation as causation.
5. Never commit secrets, production telemetry, or large raw datasets.
6. Keep collectors isolated from detector logic and validate all incoming samples.

Bug reports should include the OS, Python version, configuration with secrets removed, and a small reproducible example.
