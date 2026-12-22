# Weavem

Weavem is a local-first Python framework for developing reusable **tasks** and
composing **flows** with Prefect. Develop against editable source, then build and
publish immutable releases to an ordinary folder for reuse in other projects.

- A **task** is a callable with metadata and behavioral tests, released as Python
  or a native extension (`.so`).
- A **flow** composes tasks and application logic. A published flow pins its tasks.
- `task-store/` holds published releases. `.artifacts/` holds build/test work and
  unpublished candidates. Both locations are configurable.

## Start using Weavem

**[Official user documentation](docs/users/index.md)** is the shared starting point
for developers and coding assistants. You do not need to clone this repository
to use a released wheel.

1. [Install and check your environment](docs/users/getting-started.md).
2. [Create, test, run, publish, and reuse a project](docs/users/authoring-guide.md).
3. [Build a native task release](docs/users/native-authoring.md).

### Install Weavem 0.1.0a3

This alpha supports standard GIL-enabled, non-debug **CPython 3.12–3.15 on
Linux x86_64 with glibc 2.28+**. See [support limits](docs/users/limitations.md).
Create a virtual environment in a fresh directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
```

If your package index offers `0.1.0a3`, install the pinned version.

```bash
python -m pip install --pre 'weavem==0.1.0a3'
```

If you have a local wheel instead, place it in the current directory and
verify its SHA-256 against the trusted build record before installing it.

```bash
python -m pip install ./weavem-0.1.0a3-py3-none-any.whl
```

After either installation, check the dependencies and native compiler.

```bash
python -m pip check
weavem doctor
```

Doctor should report `ziglang==0.17.0.post0`. This replaces the compiler pin in
[Weavem 0.1.0a2](https://pypi.org/project/weavem/0.1.0a2/). The Zig maintainers
[yanked 0.17.0](https://pypi.org/project/ziglang/0.17.0/) after a partial upload.
Existing a2 installations can still work.

### What's new in 0.1.0a3

The headless framework can inspect a project without importing task code,
turn a flow composition into ordinary Python, and reject a save if the flow
has changed since it was opened. See the [release notes](docs/maintainers/releasing.md)
for the new Python APIs and recovery behavior. The experimental
`prototype/node-editor` branch is not part of `0.1.0a2` or `0.1.0a3`.

**Upgrade machines that run tasks first.** Weavem a3 reads existing schema 1
task manifests and builds new ones with schema 2. A machine running a2 cannot
read those new manifests. Keep existing releases and pins intact. Follow the
[upgrade guide](docs/users/artifact-contract.md#upgrading-from-010a2)
before publishing new tasks into a shared store.

A consumer can [run a released flow](docs/users/native-authoring.md#reuse-without-the-author-project)
from a copied `task-store/` without the author's project or a rebuild.

Weavem supplies its native compiler and verified headers. Initial installation
needs access to its Python dependencies, or a complete offline wheelhouse.
Task-specific Python packages and shared libraries remain your responsibility.

No Weavem account, registry, Docker, or central server is required. Prefect may
start a local loopback service and write local state. Task code is **not sandboxed**;
run only code from publishers you trust. A checksum detects changed bytes, not
publisher identity.

## Documentation

- [Developer users](docs/users/index.md) — installation, authoring, reuse,
  reference, and troubleshooting. This is the official user manual.
- [Maintainers and contributors](docs/maintainers/index.md) — changing, testing,
  and releasing the framework.
- [Project owner](docs/project/index.md) — project context and preserved
  historical reports, separate from current instructions.

See the [documentation directory](docs/index.md) for the audience map and filing rules.

## Getting started after cloning

If your goal is to **use** Weavem, follow the [release installation guide](docs/users/getting-started.md).
If your goal is to **change Weavem itself**, follow the
[contributor setup](docs/maintainers/index.md#work-on-the-framework).
Cloning is not a task registration or runtime requirement.

For ordinary bugs, use [GitHub issues](https://github.com/thtkha/weavem/issues).
Report suspected vulnerabilities privately using [the security policy](SECURITY.md).

## License and trademarks

The code is licensed under [Apache License 2.0](LICENSE), with attribution in
[NOTICE](NOTICE). Proprietary products and commercial services can use the code
under that license.

The **Weavem™** brand is governed separately by our [trademark policy](TRADEMARKS.md):

> If you keep it proprietary, use your own brand. If you want to call it Weavem,
> contribute back to the commons.

Using Weavem as another product's primary brand requires prior written permission,
conditioned on publishing the covered Weavem-derived implementation under an agreed
open-source license. Publishing source alone does not grant branding permission.
Truthful descriptions such as “Built with Weavem” remain allowed without implying
endorsement. These branding conditions do not change the Apache code license.
