# Maintainer publishing setup (PyPI)

GitHub preview releases contain wheel, source distribution and SHA-256 checksums. This does not mean the Python package is registered on PyPI.

The included `.github/workflows/publish-pypi.yml` is a manually dispatched, tag-only workflow. It builds and checks distributions before a separate OIDC-enabled publish job. It cannot be triggered automatically by a pull request or ordinary push. It stores no long-lived PyPI token.

## Owner setup (not yet configured)

1. Confirm the exact project name `sharelog-scrub` is available or is already owned by you. Do not try to take a name owned by another publisher.
2. Sign into your verified PyPI maintainer account yourself using a supported 2FA method. Under [Publishing](https://pypi.org/manage/account/publishing/), configure a pending Trusted Publisher for a new project, or add one under the existing project if you own it:
   - Project: `sharelog-scrub`
   - Owner: `harsh-h4x`
   - Repository: `sharelog-scrub`
   - Workflow filename: `publish-pypi.yml`
   - Environment: `pypi`
3. Configure the GitHub Actions environment named `pypi` with deployment restrictions for release tags and required maintainer review where supported.
4. After a reviewed and tagged release, manually dispatch the workflow against that tag, explicitly choosing publish. Verify build artifacts and approve the publishing environment. A successful distribution upload cannot be inferred from a workflow being configured.
5. Confirm the listing and release files at [PyPI](https://pypi.org/project/sharelog-scrub/) before advertising a PyPI install command.

Read official [Pending Trusted Publisher setup](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) and [Publishing with a Trusted Publisher](https://docs.pypi.org/trusted-publishers/using-a-publisher/). Never share API tokens, login credentials or 2FA codes in an issue or chat.
