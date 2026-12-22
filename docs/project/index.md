# Project records

**Audience: the project owner.** Read this section to understand what was tried,
what was observed, and why the project reached its present state. It is not a
second user manual or a contributor setup guide.

For current usage, open the [user documentation](../users/index.md). For changing
or releasing the framework, open the [maintainer documentation](../maintainers/index.md).

## Current orientation

The [published 0.1.0a2 alpha](https://pypi.org/project/weavem/0.1.0a2/) uses the
original [GitHub wheel](https://github.com/thtkha/weavem/releases/tag/v0.1.0a2).
The [local 0.1.0a3 candidate](../maintainers/releasing.md#010a3-local-candidate)
corrects the compiler dependency to `ziglang==0.17.0.post0`. Both cover the
headless framework and exclude the experimental editor and later core work.
See the [package metadata](../../pyproject.toml) for the checkout's version and
declared dependencies.

The framework is local-first: editable development is separate from immutable
task/flow publication, and an extracted filesystem store is sufficient for reuse.
Native authoring tools are default dependencies. See the
[current support limits](../users/limitations.md) for the actual shipped boundary,
not the recommendations in an earlier experiment.

## Reports and evidence

The [history index](history/index.md) organizes the preserved simulations,
acceptance trials, compatibility investigations, and release-readiness evidence.
Keep successes, failures, and original evidence paths together; a later passing
run does not erase an earlier failed one.

New owner-facing planning notes or decision records belong in this section.
Separate proposed work from shipped behavior, and add a dated entry to the
history index when an evaluation is complete. Do not promote a historical
recommendation to current policy merely by moving its file.
