# Class-based views for FastAPI and FastMCP

Both packages provide `@cbv` and support Python 3.12+. Each has its own source
tree, tests, lockfile, CI workflow and release cycle.

| Package | Import | Release tag | Workflow |
| --- | --- | --- | --- |
| [fastapi-cbv-router](packages/fastapi-cbv-router/) | `from fastapi_cbv_router import cbv` | `fastapi-vX.Y.Z` | [fastapi.yml](.github/workflows/fastapi.yml) |
| [fastmcp-cbv-router](packages/fastmcp-cbv-router/) | `from fastmcp_cbv_router import cbv` | `fastmcp-vX.Y.Z` | [fastmcp.yml](.github/workflows/fastmcp.yml) |

## Development

Run `make lint`, `make test` or `make build` from the repository root for both
packages. To work on one package, run the commands in its directory.

```bash
cd packages/fastmcp-cbv-router
uv sync --locked
uv run --locked pytest
uv build
```

## Releases

Each PyPI project needs a [trusted publisher](https://docs.pypi.org/trusted-publishers/)
for GitHub owner `Chelovek760`, repository `fastapi-cbv`, environment `pypi`
and the workflow filename in its row above. Use the filename alone, without
`.github/workflows/`. For the first release of a new project, register a
[pending publisher](https://pypi.org/manage/account/publishing/).
The previous FastAPI workflow used `ci.yml`. Retire that publisher after
verifying the new configuration.

1. In the package directory, set the release version using `uv version X.Y.Z`
   and commit the updated `pyproject.toml` and `uv.lock` with the release changes.
2. After merging, check out the tested commit on `main`.
3. Push only the matching tag. For example, for FastMCP 0.1.0 run the following.

```bash
git tag fastmcp-v0.1.0
git push origin fastmcp-v0.1.0
```

The release workflow checks the tag against the package version, runs tests,
and builds a wheel and a source archive. A separate publish job uploads those
artifacts to PyPI using GitHub OIDC. Branch pushes and pull requests only
run checks and builds. Legacy tags like `v0.1.2` no longer trigger a release.
