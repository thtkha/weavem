#!/usr/bin/env python3
"""Read-only checks for the reviewed Weavem a3 wheel. Never upload or execute it."""
from __future__ import annotations

import argparse
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen
import zipfile


REPOSITORY = "thtkha/weavem"
VERSION = "0.1.0a3"
WHEEL = f"weavem-{VERSION}-py3-none-any.whl"
PYPI_JSON = f"https://pypi.org/pypi/weavem/{VERSION}/json"


class PromotionError(RuntimeError):
    """The selected candidate could not be verified."""


def require(record: dict, label: str, **fields: object) -> None:
    if not isinstance(record, dict) or any(
        type(record.get(key)) is not type(value) or record[key] != value
        for key, value in fields.items()
    ):
        raise PromotionError(f"unexpected {label}")


def github(path: str) -> dict:
    response = subprocess.run(
        ["gh", "api", "--hostname", "github.com", f"repos/{REPOSITORY}{path}"],
        check=True, capture_output=True, timeout=30,
    )
    data = json.loads(response.stdout)
    if not isinstance(data, dict):
        raise PromotionError("invalid GitHub response")
    return data


def verify_run(env: dict[str, str], digest: str) -> int:
    source, run_id, artifact_id = (env.get(key, "") for key in ("SOURCE_SHA", "VERIFY_RUN_ID", "ARTIFACT_ID"))
    if not re.fullmatch("[0-9a-f]{40}", source) or not all(
        re.fullmatch("[1-9][0-9]{0,18}", number) for number in (run_id, artifact_id)
    ):
        raise PromotionError("expected a full source SHA and positive decimal run and artifact IDs")
    require(env, "dispatch context", GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/main",
            GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY=REPOSITORY, GITHUB_SHA=source,
            GITHUB_WORKFLOW_REF=f"{REPOSITORY}/.github/workflows/publish-pypi.yml@refs/heads/main",
            GITHUB_WORKFLOW_SHA=source)
    repo = github("")
    require(repo, "public repository", full_name=REPOSITORY, private=False, fork=False, default_branch="main")
    if str(repo["id"]) != env.get("GITHUB_REPOSITORY_ID"):
        raise PromotionError("repository ID changed")
    require(github("/git/ref/heads/main")["object"], "current main commit", type="commit", sha=source)
    workflow = github("/actions/workflows/verify.yml")
    require(workflow, "verification workflow", path=".github/workflows/verify.yml", state="active")
    run = github(f"/actions/runs/{run_id}")
    require(run, "verification run", id=int(run_id), workflow_id=workflow["id"], path=workflow["path"],
            event="push", head_branch="main", head_sha=source, status="completed", conclusion="success")
    for key in ("repository", "head_repository"):
        require(run[key], "verification repository", id=repo["id"], full_name=REPOSITORY)
    attempt = run["run_attempt"]
    if type(attempt) is not int or attempt < 1:
        raise PromotionError("invalid verification attempt")
    # Reruns can retain earlier artifacts, and skipped jobs need not fail the run.
    # Require the final job that consumed this build's outputs after all lanes passed.
    jobs = github(f"/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")["jobs"]
    name = f"Verified a3 wheel {artifact_id} {digest}"
    gates = [job for job in jobs if job.get("name") == name]
    if len(gates) != 1:
        raise PromotionError("no unique verification gate for this artifact and SHA-256")
    require(gates[0], "release gate", run_id=int(run_id), run_attempt=attempt, head_sha=source,
            status="completed", conclusion="success")
    artifact = github(f"/actions/artifacts/{artifact_id}")
    require(artifact, "wheel artifact", id=int(artifact_id), name=WHEEL, expired=False, digest=f"sha256:{digest}")
    require(artifact["workflow_run"], "artifact provenance", id=int(run_id), repository_id=repo["id"],
            head_repository_id=repo["id"], head_branch="main", head_sha=source)
    return attempt


def inspect_wheel(dist: Path, digest: str) -> None:
    wheel = dist / WHEEL
    if dist.is_symlink() or list(dist.iterdir()) != [wheel] or wheel.is_symlink() or not wheel.is_file():
        raise PromotionError("expected exactly one regular a3 wheel")
    with wheel.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise PromotionError("wheel SHA-256 differs from the verified artifact")
    prefix = f"weavem-{VERSION}.dist-info/"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        records = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(set(names)) != len(names) or records != [prefix + "METADATA"]:
            raise PromotionError("ambiguous wheel metadata")
        metadata = BytesParser().parsebytes(archive.read(prefix + "METADATA"))
        for key, expected in (("Name", "weavem"), ("Version", VERSION), ("Requires-Python", "<3.16,>=3.12"),
                              ("License-Expression", "Apache-2.0")):
            if metadata.get_all(key) != [expected]:
                raise PromotionError(f"unexpected wheel {key}")
        licenses = {"LICENSE", "NOTICE", "TRADEMARKS.md"}
        if set(metadata.get_all("License-File", [])) != licenses or any(
            prefix + "licenses/" + name not in names for name in licenses
        ):
            raise PromotionError("wheel is missing required licenses")


def needs_upload(digest: str) -> bool:
    try:
        with urlopen(PYPI_JSON, timeout=20) as response:
            body = response.read(1024 * 1024 + 1)
            if len(body) > 1024 * 1024:
                raise PromotionError("PyPI metadata exceeds the response limit")
            data = json.loads(body)
    except HTTPError as error:
        error.close()
        if error.code == 404:
            return True
        raise PromotionError(f"PyPI metadata request failed with HTTP {error.code}") from None
    require(data["info"], "PyPI distribution", name="weavem", version=VERSION)
    files = data["urls"]
    if not isinstance(files, list) or len(files) != 1:
        raise PromotionError("expected exactly one PyPI file")
    require(files[0], "PyPI wheel", filename=WHEEL, packagetype="bdist_wheel", yanked=False)
    require(files[0]["digests"], "PyPI digest", sha256=digest)
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "inspect", "confirm-pypi"))
    parser.add_argument("--dist", type=Path)
    args = parser.parse_args(argv)
    digest = os.environ.get("WHEEL_SHA256", "")
    try:
        if not re.fullmatch("[0-9a-f]{64}", digest):
            raise PromotionError("expected a lowercase wheel SHA-256")
        if args.action == "preflight":
            attempt = verify_run(dict(os.environ), digest)
            upload = needs_upload(digest)
            with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
                output.write(f"attempt={attempt}\nupload={str(upload).lower()}\n")
        elif args.action == "inspect":
            if args.dist is None:
                parser.error("inspect requires --dist")
            inspect_wheel(args.dist, digest)
        else:
            for attempt in range(10):
                if not needs_upload(digest):
                    break
                if attempt == 9:
                    raise PromotionError("PyPI a3 did not become visible")
                time.sleep(10)
        print(f"{args.action} passed for {WHEEL} sha256:{digest}")
        return 0
    except (PromotionError, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError,
            zipfile.BadZipFile) as error:
        print(f"a3 promotion stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
