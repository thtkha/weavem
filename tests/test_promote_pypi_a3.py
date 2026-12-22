"""Offline release policy checks. No GitHub writes, uploads or wheel execution."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import unittest
from unittest import mock
from urllib.error import HTTPError
import zipfile

from _support import ROOT, workspace

spec = importlib.util.spec_from_file_location("promotion", ROOT / "scripts/promote-pypi-a3.py")
assert spec and spec.loader
promotion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(promotion)
SHA = "a" * 40
DIGEST = "b" * 64


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.env = dict(
            VERIFY_RUN_ID="42", ARTIFACT_ID="77", SOURCE_SHA=SHA, WHEEL_SHA256=DIGEST,
            GITHUB_SHA=SHA, GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/main",
            GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY="thtkha/weavem",
            GITHUB_REPOSITORY_ID="10", GITHUB_WORKFLOW_SHA=SHA,
            GITHUB_WORKFLOW_REF="thtkha/weavem/.github/workflows/publish-pypi.yml@refs/heads/main",
        )
        self.repo = dict(id=10, full_name="thtkha/weavem", private=False, fork=False, default_branch="main")
        self.branch = dict(sha=SHA, type="commit")
        self.workflow = dict(id=20, path=".github/workflows/verify.yml", state="active")
        self.run = dict(id=42, workflow_id=20, path=self.workflow["path"], event="push", head_branch="main",
                        head_sha=SHA, status="completed", conclusion="success", run_attempt=2,
                        repository=self.repo.copy(), head_repository=self.repo.copy())
        self.gate = dict(name=f"Verified a3 wheel 77 {DIGEST}", run_id=42, run_attempt=2, head_sha=SHA,
                         status="completed", conclusion="success")
        self.jobs = dict(jobs=[self.gate])
        self.artifact = dict(id=77, name=promotion.WHEEL, expired=False, digest=f"sha256:{DIGEST}",
                             workflow_run=dict(id=42, repository_id=10, head_repository_id=10,
                                               head_branch="main", head_sha=SHA))
        routes = {
            "": self.repo, "/git/ref/heads/main": {"object": self.branch},
            "/actions/workflows/verify.yml": self.workflow, "/actions/runs/42": self.run,
            "/actions/runs/42/attempts/2/jobs?per_page=100": self.jobs, "/actions/artifacts/77": self.artifact,
        }
        self.github = self.enterContext(mock.patch.object(promotion, "github", side_effect=routes.__getitem__))

    def test_only_exact_reviewed_release_produces_outputs(self):
        with workspace("a3-") as raw:
            output = Path(raw) / "output"
            with mock.patch.dict(os.environ, self.env | {"GITHUB_OUTPUT": str(output)}, clear=True), \
                    mock.patch.object(promotion, "needs_upload", return_value=True):
                self.assertEqual(promotion.main(["preflight"]), 0)
            self.assertEqual(output.read_text(), "attempt=2\nupload=true\n")

    def test_invalid_dispatch_never_queries_github(self):
        for key, value in {
            "VERIFY_RUN_ID": "42/../1", "ARTIFACT_ID": "77,78", "GITHUB_WORKFLOW_SHA": "f" * 40,
            "SOURCE_SHA": "f" * 40, "GITHUB_REF": "refs/tags/main", "GITHUB_REPOSITORY": "fork/weavem",
            "GITHUB_EVENT_NAME": "push", "GITHUB_WORKFLOW_REF": "other", "GITHUB_SERVER_URL": "other",
        }.items():
            with self.subTest(key=key), self.assertRaises(promotion.PromotionError):
                promotion.verify_run(self.env | {key: value}, DIGEST)
        with mock.patch.dict(os.environ, self.env | {"WHEEL_SHA256": DIGEST + "\nupload=true"}):
            self.assertEqual(promotion.main(["preflight"]), 2)
        self.github.assert_not_called()

    def test_wrong_or_stale_provenance_fails_closed(self):
        for record, changes in (
            (self.repo, dict(private=True, fork=True, id=99, default_branch="other")),
            (self.branch, dict(sha="c" * 40)),
            (self.workflow, dict(path="other.yml", state="disabled_manually")),
            (self.run, dict(id=43, workflow_id=21, path="other.yml", event="pull_request", head_branch="other",
                            head_sha="d" * 40, status="queued", conclusion="failure", repository={},
                            head_repository={"id": 55, "full_name": "other/weavem"})),
            (self.jobs, dict(jobs=[self.gate, self.gate])),
            (self.gate, dict(name="Verified a3 wheel 78 " + DIGEST, run_attempt=1, conclusion="skipped")),
            (self.artifact, dict(id=78, expired=True, digest="sha256:" + "c" * 64, name="other.whl")),
            (self.artifact["workflow_run"], dict(id=43, head_branch="other", head_sha="e" * 40,
                                                 repository_id=11, head_repository_id=12)),
        ):
            for key, value in changes.items():
                with self.subTest(key=key, value=value), mock.patch.dict(record, {key: value}):
                    with self.assertRaises(promotion.PromotionError):
                        promotion.verify_run(self.env, DIGEST)


class WheelTests(unittest.TestCase):
    def test_manifest_rewrites_renaming_links_and_bad_metadata_cannot_substitute_bytes(self):
        with workspace("a3-") as raw:
            dist = Path(raw) / "dist"
            dist.mkdir()
            path = dist / promotion.WHEEL
            prefix = "weavem-0.1.0a3.dist-info/"
            for version in ("0.1.0a2", "0.1.0a3"):
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr(prefix + "METADATA", f"Name: weavem\nVersion: {version}\n"
                                     "Requires-Python: <3.16,>=3.12\nLicense-Expression: Apache-2.0\n"
                                     "License-File: LICENSE\nLicense-File: NOTICE\nLicense-File: TRADEMARKS.md\n")
                    for name in ("LICENSE", "NOTICE", "TRADEMARKS.md"):
                        archive.writestr(prefix + "licenses/" + name, "fixture")
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if version == "0.1.0a2":
                    with self.assertRaisesRegex(promotion.PromotionError, "Version"):
                        promotion.inspect_wheel(dist, digest)
            promotion.inspect_wheel(dist, digest)
            with self.assertRaisesRegex(promotion.PromotionError, "SHA-256"):
                promotion.inspect_wheel(dist, DIGEST)
            manifest = dist / "SHA256SUMS"
            manifest.write_text(f"{digest}  {path.name}\n")
            with self.assertRaises(promotion.PromotionError):
                promotion.inspect_wheel(dist, digest)
            manifest.unlink()
            path.symlink_to(path.rename(Path(raw) / "other.whl"))
            with self.assertRaises(promotion.PromotionError):
                promotion.inspect_wheel(dist, digest)

    def test_only_404_allows_upload_and_only_identical_public_file_is_a_noop(self):
        for status in (404, 500):
            with mock.patch.object(promotion, "urlopen", side_effect=HTTPError("", status, "", {}, None)):
                if status == 404:
                    self.assertTrue(promotion.needs_upload(DIGEST))
                else:
                    with self.assertRaises(promotion.PromotionError):
                        promotion.needs_upload(DIGEST)
        wheel = dict(filename=promotion.WHEEL, packagetype="bdist_wheel", yanked=False, digests={"sha256": DIGEST})
        info = dict(name="weavem", version="0.1.0a3")
        for files in ([wheel], [], [wheel, wheel], [wheel | {"yanked": True}], [wheel | {"digests": {}}],
                      [wheel | {"filename": "other.whl"}], [wheel | {"packagetype": "sdist"}]):
            response = io.BytesIO(json.dumps(dict(info=info, urls=files)).encode())
            with self.subTest(files=files), mock.patch.object(promotion, "urlopen", return_value=response):
                if files == [wheel]:
                    self.assertFalse(promotion.needs_upload(DIGEST))
                else:
                    with self.assertRaises(promotion.PromotionError):
                        promotion.needs_upload(DIGEST)


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflows = ROOT / ".github/workflows"
        cls.verify = (workflows / "verify.yml").read_text()
        cls.publish = (workflows / "publish-pypi.yml").read_text()

    def test_release_guide_matches_raw_wheel_and_dispatch_inputs(self):
        guide = (ROOT / "docs/maintainers/releasing.md").read_text().split("## 0.1.0a2", 1)[0]
        inputs = re.findall(r"^      (\w+):$", self.publish.split("permissions:", 1)[0], re.MULTILINE)
        self.assertCountEqual(re.findall(r"^\| `(\w+)` \|", guide, re.MULTILINE), inputs)
        for key in inputs:
            self.assertIn(f"{key}=%s", self.verify)
        self.assertIn("archive: false", self.verify)
        self.assertIn("raw wheel", guide)
        self.assertIn("`publish-pypi.yml` on `main`", guide)

    def test_one_build_and_blocking_verification_lanes(self):
        self.assertEqual(self.verify.count("pip wheel --no-deps ."), 1)
        self.assertIn("archive: false", self.verify)
        self.assertEqual(self.verify.count("artifact-ids: ${{ needs.build-wheel.outputs.artifact-id }}"), 3)
        self.assertEqual(self.verify.count("WHEEL_SHA256: ${{ needs.build-wheel.outputs.sha256 }}"), 4)
        self.assertEqual(self.verify.count("python: ['3.12', '3.13', '3.14', '3.15']"), 2)
        self.assertEqual(self.verify.count("python -m unittest discover -s tests -v"), 2)
        self.assertEqual(self.verify.count('export WEAVEM_TEST_WHEEL="$GITHUB_WORKSPACE/dist/$WHEEL"'), 2)
        self.assertEqual(self.verify.count("-I verify-installed-wheel.py"), 2)
        self.assertEqual(self.verify.count('-I "$RUNNER_TEMP/verify-user-docs.py"'), 2)
        self.assertIn("check-latest: true", self.verify)
        self.assertIn("allow-prereleases: false", self.verify)
        self.assertNotIn("continue-on-error:", self.verify)
        self.assertNotIn(": write", self.verify)
        consumer = self.verify.split("\n  native-handoff:\n")[1].split("\n  latest-python-release-gate:")[0]
        self.assertNotIn("checkout@", consumer)
        self.assertIn("sha256sum --strict -c -", consumer)
        self.assertIn('-I "$handoff/verify-native-handoff.py"', consumer)
        self.assertIn("needs: [build-wheel, supported-python, native-handoff, latest-python-release-gate]", self.verify)
        self.assertIn("Verified a3 wheel ${{ needs.build-wheel.outputs.artifact-id }} ${{ needs.build-wheel.outputs.sha256 }}", self.verify)

    def test_manual_main_only_and_no_untrusted_execution_with_oidc(self):
        triggers = self.publish.split("permissions:", 1)[0]
        self.assertIn("workflow_dispatch:", triggers)
        self.assertNotIn("pull_request", triggers)
        self.assertNotIn("push:", triggers)
        self.assertEqual(triggers.count("required: true"), 4)
        for check in ("github.ref == 'refs/heads/main'", "github.repository == 'thtkha/weavem'",
                      "github.event.repository.private == false", "promote-pypi-a3.py preflight"):
            self.assertIn(check, self.publish)
        self.assertEqual(self.publish.count(": write"), 1)
        protected = self.publish.split("\n  publish:\n")[1].split("\n  public-install:\n")[0]
        for check in ("id-token: write", "name: pypi", "needs: candidate", "needs.candidate.outputs.upload == 'true'",
                      "git/ref/heads/main", "actions/artifacts/$ARTIFACT_ID/zip", "sha256sum --strict -c -",
                      "packages-dir: dist/", "pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086"):
            self.assertIn(check, protected)
        self.assertEqual(protected.count("uses:"), 1)
        for forbidden in ("checkout@", "python ", "pip ", "scripts/", "unzip ", "secrets.", "skip-existing:"):
            self.assertNotIn(forbidden, protected)
        for forbidden in ("pip wheel", "-m build", "--clobber", "release upload", "git tag "):
            self.assertNotIn(forbidden, self.publish)
        public = self.publish.split("\n  public-install:\n")[1]
        self.assertIn("promote-pypi-a3.py confirm-pypi", public)
        self.assertIn("--index-url https://pypi.org/simple --dest dist weavem==0.1.0a3", public)
        self.assertLess(public.index("inspect --dist dist"), public.index("pip --isolated install"))
        self.assertIn("-I verify-public-a3.py", public)
