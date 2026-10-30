"""Task validation, testing, build and promotion."""
from __future__ import annotations

import compileall
import importlib.machinery
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time

from .config import resolve_project
from .contracts import ContractError, Manifest, SourceSpec, module_leaf, require_supported_runtime, sha256_file, source_digest
from .store import ArtifactRef, LocalStore, TaskStore
from .interfaces import source_interface


class BuildError(RuntimeError):
    """A source task could not safely be promoted."""


def _safe_rmtree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


def _source_path(spec: SourceSpec, config_path: Path) -> Path:
    path = (config_path.parent / spec.source_path).resolve()
    try:
        path.relative_to(config_path.parent.resolve())
    except ValueError as exc:
        raise BuildError("source path escapes task directory") from exc
    if not path.is_file():
        raise BuildError(f"source module does not exist: {spec.source_path}")
    return path


def validate(task_dir: str | Path) -> tuple[SourceSpec, Path, Path]:
    """Read and validate task.toml, returning spec, config, source paths."""
    root = Path(task_dir).resolve()
    config = root / "task.toml"
    if not config.is_file():
        raise BuildError(f"missing task.toml in {root}")
    try:
        spec = SourceSpec.from_toml(config)
    except (OSError, ValueError, ContractError) as exc:
        raise BuildError(str(exc)) from exc
    source = _source_path(spec, config)
    return spec, config, source


def _snapshot(config: Path, source: Path, destination: Path) -> tuple[Path, Path]:
    """Copy exactly the source and tests that are to be validated/promoted."""
    snapshot_root = destination / "source"
    snapshot_root.mkdir()
    snapshot_source = snapshot_root / source.name
    shutil.copyfile(source, snapshot_source)
    tests_dir = config.parent / "tests"
    if not tests_dir.is_dir():
        raise BuildError("task source tests are required in tests/")
    shutil.copytree(tests_dir, snapshot_root / "tests")
    return snapshot_root, snapshot_source


def test(task_dir: str | Path, *, work_dir: str | Path | None = None,
         project: str | Path | None = None) -> None:
    """Compile a work-directory snapshot and run its stdlib unittest suite."""
    require_supported_runtime()
    _, config, source = validate(task_dir)
    project_config = resolve_project(project, work_dir=work_dir)
    work_root = project_config.work_dir
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="test-", dir=work_root) as temporary:
        snapshot_root, snapshot_source = _snapshot(config, source, Path(temporary))
        _check_snapshot(snapshot_root, snapshot_source)


def _check_snapshot(snapshot_root: Path, snapshot_source: Path) -> None:
    if not compileall.compile_file(snapshot_source, quiet=1, force=True):
        raise BuildError("task source does not compile")
    before_test_bytes = snapshot_source.read_bytes()
    _run_source_tests(snapshot_root)
    if snapshot_source.read_bytes() != before_test_bytes:
        raise BuildError("task source tests mutated the build snapshot")


def _run_source_tests(snapshot_root: Path, *, compiled: tuple[Path, str, str] | None = None) -> None:
    loader = ""
    arguments = []
    label = "task source"
    if compiled is not None:
        artifact, leaf, alias = compiled
        label = "compiled artifact"
        arguments = [str(artifact.resolve()), leaf, alias]
        loader = (
            "import importlib.util\n"
            "spec=importlib.util.spec_from_file_location(sys.argv[2],sys.argv[1])\n"
            "module=importlib.util.module_from_spec(spec)\n"
            "sys.modules[sys.argv[2]]=module\n"
            "spec.loader.exec_module(module)\n"
            "sys.modules[sys.argv[3]]=module\n"
        )
    script = (
        "import sys,unittest\n"
        + loader +
        "suite=unittest.defaultTestLoader.discover('tests')\n"
        "if not suite.countTestCases(): raise SystemExit(3)\n"
        "raise SystemExit(not unittest.TextTestRunner().run(suite).wasSuccessful())\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", script, *arguments], cwd=snapshot_root,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"},
        text=True, capture_output=True, check=False,
    )
    if completed.returncode == 3:
        raise BuildError(f"{label} tests must contain at least one test")
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise BuildError(f"{label} tests failed: {detail}")


def _test_compiled(snapshot_root: Path, source: Path, artifact: Path, leaf: str) -> None:
    """Rerun the authored suite with only the compiled implementation available."""
    original = artifact.read_bytes()
    with tempfile.TemporaryDirectory(prefix="compiled-tests-", dir=artifact.parent) as temporary:
        root = Path(temporary)
        shutil.copytree(snapshot_root / "tests", root / "tests")
        _run_source_tests(root, compiled=(artifact, leaf, source.stem))
    if not artifact.is_file() or artifact.read_bytes() != original:
        raise BuildError("compiled artifact tests mutated the native payload")


def _run(command: list[str], *, cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise BuildError(detail or f"build command failed: {command[0]}")


def _smoke(staging: Path) -> None:
    """Import solely from staged payload and verify its bare export is callable."""
    script = (
        "import importlib.util,json,pathlib,sys\n"
        "root=pathlib.Path(sys.argv[1]); m=json.loads((root/'manifest.json').read_text())\n"
        "p=root/m['artifact_name']; s=importlib.util.spec_from_file_location(m['module_leaf'],p)\n"
        "if s is None or s.loader is None: raise RuntimeError('cannot load artifact')\n"
        "mod=importlib.util.module_from_spec(s); sys.modules[m['module_leaf']]=mod; s.loader.exec_module(mod)\n"
        "fn=getattr(mod,m['export'])\n"
        "if not callable(fn): raise RuntimeError('export is not callable')\n"
        "from prefect import Task\n"
        "if isinstance(fn, Task): raise RuntimeError('export is already a Prefect Task')\n"
    )
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run([sys.executable, "-I", "-c", script, str(staging.resolve())], cwd=staging,
                               env=env, text=True, capture_output=True, check=False)
    if completed.returncode:
        raise BuildError(f"artifact smoke failed: {completed.stderr.strip() or completed.stdout.strip()}")


def _manifest(spec: SourceSpec, leaf: str, artifact_name: str, artifact: Path,
              source_hash: str, build: dict[str, str], *, interface: dict) -> Manifest:
    return Manifest(
        schema=2, task_id=spec.task_id, version=spec.version, backend=spec.backend,
        module_leaf=leaf, export=spec.export, artifact_name=artifact_name,
        artifact_sha256=sha256_file(artifact), artifact_size=artifact.stat().st_size,
        source_digest=source_hash, python_cache_tag=sys.implementation.cache_tag,
        platform=sysconfig.get_platform(), ext_suffix=(importlib.machinery.EXTENSION_SUFFIXES[0] if spec.backend == "cython" else None),
        dependencies=spec.dependencies, build=build, description=spec.description,
        inputs=spec.inputs, output=spec.output, interface=interface,
    )


def _build_python(source: Path, staging: Path, leaf: str) -> Path:
    target = staging / f"{leaf}.py"
    shutil.copyfile(source, target)
    return target


def _build_cython(source: Path, staging: Path, leaf: str) -> tuple[Path, dict[str, str]]:
    from .native import NativeError, compile_native
    try:
        return compile_native(source, staging, leaf)
    except NativeError as exc:
        raise BuildError(str(exc)) from exc


def build(task_dir: str | Path, *, work_dir: str | Path | None = None,
          project: str | Path | None = None) -> ArtifactRef:
    """Create a verified, unpublished artifact candidate in the project work root."""
    require_supported_runtime()
    spec, config, source = validate(task_dir)
    project_config = resolve_project(project, work_dir=work_dir)
    work_root = project_config.work_dir
    work_root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="build-", dir=work_root))
    try:
        snapshot_root, snapshot_source = _snapshot(config, source, staging)
        _check_snapshot(snapshot_root, snapshot_source)
        source_bytes = snapshot_source.read_bytes()
        source_hash = source_digest(source_bytes, spec.to_mapping())
        interface = source_interface(source_bytes, spec.export)
        leaf = module_leaf(spec.task_id, spec.version, source_hash)
        if spec.backend == "python":
            artifact = _build_python(snapshot_source, staging, leaf)
            build_facts = {"backend": "python"}
        elif spec.backend == "cython":
            artifact, native_facts = _build_cython(snapshot_source, staging, leaf)
            _test_compiled(snapshot_root, snapshot_source, artifact, leaf)
            build_facts = {"backend": "cython", "python": sys.version, **native_facts}
        else:
            raise BuildError(f"unsupported backend: {spec.backend}")
        _safe_rmtree(snapshot_root)
        manifest = _manifest(spec, leaf, artifact.name, artifact, source_hash, build_facts, interface=interface)
        (staging / "manifest.json").write_bytes(manifest.to_json_bytes())
        _smoke(staging)
        _safe_rmtree(staging / "__pycache__")
        if ((staging / "manifest.json").read_bytes() != manifest.to_json_bytes()
                or sha256_file(artifact) != manifest.artifact_sha256
                or {entry.name for entry in staging.iterdir()} != {"manifest.json", artifact.name}):
            raise BuildError("artifact smoke import mutated the candidate")
        candidate = work_root / f"candidate-{spec.task_id.replace('.', '-')}-{source_hash[:16]}-{time.time_ns()}"
        # Candidates remain available for a separately authorized publish operation.
        os.replace(staging, candidate)
        staging = None
        return ArtifactRef(candidate)
    finally:
        if staging is not None:
            _safe_rmtree(staging)


def publish(candidate: ArtifactRef | str | Path, *, store: TaskStore | str | Path | None = None,
            project: str | Path | None = None) -> ArtifactRef:
    """Publish an existing candidate verbatim; this never rebuilds task source."""
    project_config = resolve_project(project)
    if store is None:
        actual_store: TaskStore = LocalStore(project_config.store_path)
    elif isinstance(store, (str, Path)):
        actual_store = LocalStore(resolve_project(project, store=store).store_path)
    else:
        actual_store = store
    root = candidate.root if isinstance(candidate, ArtifactRef) else Path(candidate)
    return actual_store.publish(root)
