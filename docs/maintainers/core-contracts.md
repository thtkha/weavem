# Core contracts — unreleased source design

**Status: implementation contract, not shipped functionality.** See the
[delivery record](../project/core-evolution.md) for actual progress and evidence.

## Boundaries

Ordinary Python is authoritative. The editor is an optional authoring adapter;
it does not execute a different workflow model. Prefect owns orchestration,
task runners, retries and scheduling. A flow is the deployment unit; submitting
a task inside that flow is not deploying a separate service. No new dependency,
expression evaluator, automatic coercion, implicit per-item processing or
Weavem scheduler belongs in this work.

## Inspection and diagnostics

`Project.inspect()` is a read-only, versioned JSON-compatible report with
project information, task/flow/binding/release records and diagnostics. Invalid
items retain an identifiable path or alias. Diagnostics have stable code,
severity, message, location and optional remediation. Incomplete inventory is
explicit; invalid configuration preventing trustworthy roots fails outright.

`Project.metadata()` retains its existing schema-1 shape and strict failure
behavior. Both use shared discovery/validation, including configured flow roots,
rather than independently scanning or calling editor-private methods. Inspection
must not import payloads, evaluate annotations, start Prefect, access network
services, or modify the filesystem.

## Callable interfaces and artifact compatibility

Expose a language-level interface, separate from form widgets. Record names,
Python parameter kinds, requiredness, default presence versus default value
known, annotation text, documentation and declared returns. Track declaration
origin and incompleteness. A missing default, a known `None` default and an
unrepresentable dynamic default are different facts. Annotations do not enforce
types or prove behavior. Never import code or evaluate annotation/default
expressions for inspection. Descriptive legacy metadata stays advisory.

Generate the interface from the exact source snapshot being built and embed it
in new **task manifest schema 2**. Readers accept schemas 1 and 2. Schema-1
canonical serialization and digests must remain byte-identical; do not emit a
new empty field when reserializing an old manifest. Schema 2 requires a valid,
versioned interface, including an honest incomplete description when needed.

Task source metadata (`SourceSpec`), flow source metadata (`FlowSpec`) and flow
manifests remain schema 1. Separate their version constants from task artifact
versions. Keep manifest plus payload as the two-file artifact layout. Interface
bytes are covered by the manifest pin. Existing published artifacts are never
rewritten, and a published identity cannot be reused for different bytes.

Older Weavem readers correctly reject schema 2; new readers support existing
schema-1 releases. No additional author-maintained parameter metadata is needed.

The public inspection helpers are `source_interface(source, export='run')` and
`legacy_interface(inputs=(), output='Any', description=None)` in
`weavem.interfaces`. Interface schema 1 contains `origin`, `complete`,
`parameters`, `returns`, `description` and `limitations`. Parameter entries
preserve `kind`, `required`, `has_default` and `default_known`; `default` is
present only when safely known. Additional field/choice descriptions are
advisory, not runtime guarantees. Legacy prose does not become a fabricated
callable signature.

## Composition semantics

The public composition layer validates supported calls and emits ordinary flow
source; it is not a graph executor. Steps use project task aliases and distinct
call-instance IDs, not editor catalog keys. Named arguments have exactly one
origin: a literal or upstream-result reference. References may select explicit
string keys or non-negative integer indexes. Outputs are explicitly named.

| Authoring action | Python meaning | Failure/limits |
| --- | --- | --- |
| Literal argument | `b(limit=100)` | Initial portable literals are JSON-compatible finite values; no expression evaluation |
| Whole-result wire | `b(text=a)` | Source step and destination argument must be explicit |
| Selected field/index | `b(text=a['items'][0]['body'])` | Missing keys/indexes retain normal Python runtime failures; observed fields are not guarantees |
| Fan-out | `b(value=a)` and `c(value=a)` | Reuse the actual result; do not rerun A or implicitly copy/iterate it |
| Fan-in | `d(left=b, right=c)` | Separate argument bindings, not automatic zip/append/join |
| Branches/repeated joins | Normal calls in dependency-respecting order | Support arbitrary DAG shape within the documented subset, not only chains |
| Repeated task | Multiple calls using the same task alias | Each step is a separate invocation |
| Independent calls | Preserve valid explicit step/source order | Canvas movement cannot reorder side effects |
| Concurrency | Only explicit ordinary Python/Prefect semantics | Fan-out does not imply concurrent execution; no new visual concurrency feature in this milestone |
| Unsupported Python | Preserve ordinary source; visual adapter marks source-only | Never silently normalize or prohibit otherwise valid runtime code |

Reject cycles, duplicate IDs, dangling references, invalid argument identifiers
and competing assignments. Validate known argument-binding constraints when an
interface can establish them; unknown information must not fabricate a
compatibility guarantee. The initial generated subset uses named arguments;
positional-only/variadic or advanced control flow can remain source-only.

One shared validator/emitter serves visual and nonvisual authoring consumers.
Use stable dependency ordering, preserving an already-valid authored order.
Support node/call identity comments for round-trip without coupling execution to
canvas coordinates. Arbitrary Python is not promised a universal graph parser.

Public operations are `validate_composition(data, aliases=None, interfaces=None)`
and `emit_flow(data, export=None)` in `weavem.composition`. The initial mapping
contract is:

```json
{
  "schema": 1,
  "name": "document_summary",
  "steps": [
    {"id": "read", "task": "read_document", "arguments": {
      "path": {"kind": "literal", "value": "report.txt"}
    }},
    {"id": "summarize", "task": "summarize", "arguments": {
      "text": {"kind": "result", "step": "read", "path": ["body"]}
    }}
  ],
  "outputs": {"summary": {"kind": "result", "step": "summarize"}}
}
```

The validator returns a `CompositionPlan`; the emitter returns Python source.
Omitting `path` selects the whole result. Generic `weavem-step` comments retain
call identity. These records have no browser coordinates or rendering policy.

## Safe source authoring

Public `weavem.authoring` operations read source/metadata/revision and write with
an expected revision; `weavem.composition` validates and emits supported source.
Keep files in their ordinary configured flow locations and preserve existing
source filenames. New definitions use the first configured flow root.

Operations are `read_flow(name, project=None, companion_names=())` and
`write_flow(name, source, metadata, expected_revision, project=None,
companions=None)`; companion arguments are keyword-only. They return a
`FlowDocument` with raw source/metadata text, parsed flow specification, paths,
revision and requested opaque companion bytes. A new definition requires a
null expected revision; replacement requires the matching current revision.

Source/metadata writes require process locking, journal-backed atomic recovery,
path/symlink checks and stale-revision rejection. Adapters may explicitly include
bounded opaque sibling companion files in the same transaction and revision,
so extracting persistence does not weaken existing source/metadata/layout
atomicity. The core gives companion bytes no layout or execution meaning.

Opening/saving an unchanged visual flow preserves the original source. Visual
authoring must reject rewriting unsupported code. Explicit source-editing tools
can still author ordinary Python through the revision-aware source API.

## Errors and observation

Preserve ordinary exception classes/causes and allow an optional structured
`TaskError`. Provide bounded diagnostic serialization with no implicit export
of locals, environment, credentials or complete execution payloads. Do not claim
that arbitrary exception text is automatically secret-free.

An opt-in observation scope/callback reports available execution facts through
the normal loader/task boundary. Observers do not own execution state or change
results, exceptions or Prefect retry decisions. Report ordinary observer
failures separately; do not suppress process-control exceptions. No new run
database/event bus is needed. The editor's limited source tracing remains an
adapter, not a claim to trace every Python construct.

Current source exports `observe(callback)` and `TaskError` from `weavem`.
`observe` is a synchronous context manager yielding an observation scope with
bounded `observer_errors`. Events carry schema 1, event name, invocation identity
and task/flow identity, not argument/result payloads. Available facts are
`task.invocation.started`, `task.resolved`, `task.invocation.completed`,
`task.invocation.failed`, `flow.loaded`, and flow invocation started/completed/
failed. These are not Prefect orchestration-state transitions. Callbacks can run
on task-runner threads and must synchronize their own shared mutable state.

## Verification contract

Every semantics row needs a runnable regression. Compare generated saved Python
with handwritten references using controlled task fixtures; assert arguments,
counts, relevant ordering, returns and exceptions. Include Python/native and
published dependency paths. Do not use an alternate graph executor as proof.

After headless acceptance, migrate the prototype through these APIs and verify
real browser wiring plus the same installed candidate through GUI, CLI and
Python. Preserve local bridge token/origin/loopback boundaries and browser-only
layout/presentation. Record local/remote/platform limitations explicitly.
