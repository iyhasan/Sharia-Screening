# Release & Deployment

## Local install
```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
```

## Tests
```bash
pytest
```

## Build distributions
```bash
python -m build
```

## Publish (TestPyPI)
```bash
python -m twine upload --repository testpypi dist/*
```

## Publish (PyPI)
```bash
python -m twine upload dist/*
```

## Versioning
- `0.MINOR.PATCH` while in development, then dates (`YYYY.M.D`, e.g. `2027.1.15`), which
  rank above every 0.x (owner decision 2026-12-24). PyPI drops leading zeros.
- pip ranks the old `2026.3.8` above every 0.x, so it must stay yanked on PyPI.
- Bump `version` in `pyproject.toml`.
- Tag the release: `git tag vX.Y.Z`.

## Release checklist
GitHub comes first, PyPI last (owner decision 2026-12-31).
- [ ] Update version in `pyproject.toml` and date the heading in `CHANGELOG.md`
- [ ] Update README if behavior or CLI changes
- [ ] Run tests (`pytest`), push the branch and wait for the GitHub checks
- [ ] Merge into `main` and push
- [ ] Tag the release commit (`git tag -a vX.Y.Z`) and push the tag
- [ ] Build sdist/wheel from the tag (`python -m build`) and run `twine check`
- [ ] The owner uploads to PyPI
- [ ] Compare the files on PyPI with the ones built
