"""Exercise the installed-wheel CI steps with a recording Python executable."""
import os
from pathlib import Path
import runpy
import subprocess
import unittest

import yaml

from _support import ROOT, workspace


class VerifyWorkflowTests(unittest.TestCase):
    jobs = yaml.safe_load((ROOT / ".github/workflows/verify.yml").read_text())["jobs"]
    lanes = (("supported-python", "3.13"), ("latest-python-release-gate", "latest"))

    def run_step(self, job, lane, runner, script):
        steps = self.jobs[job]["steps"]
        (body,) = (s["run"] for s in steps if f"scripts/{script}" in s.get("run", ""))
        matrix = lane if job == "supported-python" else ""
        python = runner / f"weavem-wheel-{lane}/bin/python"
        python.parent.mkdir(parents=True)
        python.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
        python.chmod(0o700)
        result = subprocess.run(
            ["bash", "-ec", body.replace("${{ matrix.python }}", matrix)],
            cwd=ROOT, env={**os.environ, "RUNNER_TEMP": str(runner), "GITHUB_WORKSPACE": str(runner)},
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((runner / script).read_bytes(), (ROOT / "scripts" / script).read_bytes())
        return result.stdout.splitlines()

    def test_isolated_docs_include_all_link_targets(self):
        for job, lane in self.lanes:
            with self.subTest(job=job), workspace("ci-docs-") as raw:
                runner = Path(raw)
                wheel = runner / "dist/weavem-fixture.whl"
                wheel.parent.mkdir()
                wheel.touch()
                script = "verify-user-docs.py"
                args = self.run_step(job, lane, runner, script)
                bundle = runner / f"weavem-user-docs-{lane}"
                self.assertEqual(args[1:], [
                    "-I", str(runner / script), "--docs", str(bundle / "docs"), "--wheel", str(wheel),
                    "--work-dir", str(runner / f"weavem-user-docs-evidence-{lane}"),
                ])
                self.assertTrue((bundle / "README.md").is_file())
                self.assertTrue((bundle / "docs/index.md").is_file())
                self.assertFalse((bundle / "src").exists())
                runpy.run_path(str(runner / script))["validate_links"](bundle / "docs")

    def test_editor_uses_the_lane_environment_and_work_directory(self):
        for job, lane in self.lanes:
            with self.subTest(job=job), workspace("ci-editor-") as raw:
                runner = Path(raw)
                script = "verify-installed-editor.py"
                self.assertEqual(self.run_step(job, lane, runner, script), [
                    str(runner), "-I", script, "--work-dir", str(runner / f"weavem-editor-{lane}"),
                ])
                (upload,) = (s for s in self.jobs[job]["steps"] if s.get("name") == "Upload installed-wheel evidence")
                paths = upload["with"]["path"].replace("${{ matrix.python }}", lane if job == "supported-python" else "")
                self.assertIn("${{ runner.temp }}/weavem-editor-" + lane, paths.splitlines())
