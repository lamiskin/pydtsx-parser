# Contributing

Thanks for your interest in improving `pydtsx-parser`.

## The one rule that matters most

**Never contribute real SSIS packages, extracts, or production data.**

SSIS files are unusually leaky: they routinely embed internal server names, UNC
paths, database schemas, domain usernames, and sometimes credentials. Everything
you contribute — every test input, every example, every issue attachment — must
be synthetic. The only exceptions already in the repository are the sanitised
public samples in `tests/fixtures/real_world/`, whose README records their
provenance.

If you are debugging against a real package, reduce it to a minimal synthetic
snippet that reproduces the behaviour before opening an issue or PR.

## Setup

This project uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/lamiskin/pydtsx-parser
cd pydtsx-parser
uv sync --all-extras
uv run pre-commit install
```

## Everyday commands

```bash
uv run pytest                    # run the test suite
uv run pytest --cov             # with coverage
uv run ruff check --fix         # lint
uv run ruff format              # format
uv run mypy                     # type check
```

All four must pass before a PR can merge; CI runs them on Python 3.11–3.15
across Linux, Windows, and macOS.

## Testing against your own packages

Integration tests look for an optional `examples/` directory at the repository
root and skip cleanly when it is absent. You can drop your own SSIS projects
there to exercise the parser locally — `examples/` is gitignored, so they will
not be committed. Keep it that way.

## Commit messages

This project uses [Conventional Commits](https://www.conventionalcommits.org/).
Release automation reads them, so the prefix determines the version bump:

| Prefix | Effect |
|---|---|
| `fix:` | patch release |
| `feat:` | minor release |
| `feat!:` or `BREAKING CHANGE:` | major release |
| `deps:`, `docs:`, `perf:`, `revert:` | patch release |
| `ci:`, `test:`, `chore:`, `refactor:`, `style:`, `build:` | no release |

Example: `feat: extract Lookup transformation cache settings`

Dependency updates that only touch `uv.lock` use `chore:`, because the lock file
is not part of the published package. Use `fix(deps):` when you change a runtime
constraint in `pyproject.toml`, since that does reach users.

## Releases are automated

Do not bump versions or edit `CHANGELOG.md` by hand.
[release-please](https://github.com/googleapis/release-please) watches `main`,
maintains a release PR, and merging it tags a GitHub Release, which publishes to
PyPI via Trusted Publishing.

For a full release, GitHub Actions pauses at the `pypi` deployment environment
for manual approval before publishing. A maintainer must review and approve the
deployment in the Actions run; do not assume the release is published until
that environment gate is approved and the publish job succeeds. No manual
package upload is needed. Pre-releases publish to TestPyPI through the
`testpypi` environment.

### Dry run (maintainers)

To test the pipeline without touching real PyPI, run the **Publish** workflow
manually (`workflow_dispatch`) with target `testpypi`. It builds, validates the
metadata, smoke-tests the wheel, and publishes to TestPyPI once the `testpypi`
environment is approved. The PyPI job is unreachable from that trigger. An index
never accepts the same version twice, so the upload fails if that version is
already on TestPyPI.

## Adding a new extractor

Extractors live in `pydtsx_parser/extractors/` and take an `ET.Element`,
returning plain dicts and lists. Keep them pure — file I/O belongs in
`pydtsx_parser/parsers/`. Add the extractor to the relevant parser, then cover
it with both example-based tests and, where the shape allows, a Hypothesis
property test.
