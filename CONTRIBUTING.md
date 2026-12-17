# Contributing

Issues and pull requests are welcome.

## Setup

```bash
pip install -e ".[dev,mcp,perception]"
pytest
ruff check .
```

The tests run offline with a scripted fake model (`tests/fake_llm.py`). Worker tests are skipped when optional
libraries are missing; the expert tests run only when `OMNI_AGENT_EXPERTS_PYTHON` points to an environment made
by `scripts/setup_experts.sh`.

## Guidelines

- New features are plugins (see [docs/extending.md](docs/extending.md)); the kernel stays free of model and
  modality logic.
- Every config key is declared in the plugin's `options` with a default and a one-line help. After changing
  options or presets, regenerate the reference: `python scripts/gen_config_docs.py`.
- Every string the model can see goes into a `Text` table with `en` and `zh` entries. The `zh` entries and
  `omni_agent/prompts/zh/` are the texts of the evaluated system; change them only together with a new evaluation.
- Changes to the default presets change the evaluated configuration; say so in the pull request.
- Keep code comments for non-obvious reasons; prefer short docstrings.
- Do not commit API keys, `.env` files or run directories.

## Releases

The version lives in `omni_agent/__init__.py` (`__version__`); `pyproject.toml` reads it from there. To release:
update `CHANGELOG.md`, bump `__version__`, commit, then push a tag `vX.Y.Z` that matches it. The tag triggers
`.github/workflows/publish.yml` (build, `twine check`, upload to PyPI as `omni-agent-harness` through Trusted
Publishing, no token) and `.github/workflows/docker.yml` (images `ghcr.io/omni-verses/omni-agent:X.Y.Z`,
`:latest`, `:X.Y.Z-full`, `:full`). `ci.yml` runs ruff, the tests on Python 3.10 to 3.12 and a build check on
every push to `main` and every pull request.
