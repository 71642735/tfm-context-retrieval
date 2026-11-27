"""Pruebas del lanzador reconstruido de generacion/aplicabilidad (pilot_p1.run_generation). Sin API, sin red, sin escrituras en el run conservado."""
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from pilot_p1 import orchestrator as O
from pilot_p1 import run_generation as R

MANIFEST = R.PROTECTED / O.MANIFEST
HAVE_RUN = MANIFEST.is_file()


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = R.main(argv)
    return code, out.getvalue(), err.getvalue()


class RunGeneration(unittest.TestCase):
    def tmp_run_dir(self, name="p1_run_tmp"):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Path(td.name) / name

    @unittest.skipUnless(HAVE_RUN, "ejecucion conservada no disponible")
    def test_check_reproduces_the_preserved_manifest_without_writing(self):
        before = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in R.PROTECTED.rglob("*") if p.is_file()}
        code, out, _ = run(["check"])
        self.assertEqual(code, 0, out)
        self.assertIn("36 condiciones", out)
        self.assertIn("gemini-3.5-flash-lite", out)
        after = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in R.PROTECTED.rglob("*") if p.is_file()}
        self.assertEqual(before, after)                                  # el modo check no escribe en la ejecucion conservada

    @unittest.skipUnless(HAVE_RUN, "ejecucion conservada no disponible")
    def test_check_detects_a_different_configuration(self):
        d = self.tmp_run_dir()
        d.mkdir()
        manifest = json.loads(MANIFEST.read_bytes().decode("utf-8"))
        manifest["model"] = "otro-modelo"                                 # configuracion distinta de la actual
        (d / O.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        code, _, err = run(["check", "--out-dir", str(d)])
        self.assertEqual(code, 1)
        self.assertIn("model", err)

    def test_generate_and_gate_refuse_to_write_in_the_preserved_run(self):
        for mode in ("generate", "gate"):
            code, _, err = run([mode, "--out-dir", str(R.PROTECTED)])
            self.assertEqual(code, 2, mode)
            self.assertIn("p1_run_search_replace_final", err)

    def test_generate_requires_an_api_key_in_the_environment_and_creates_nothing(self):
        d = self.tmp_run_dir()
        env = {k: v for k, v in os.environ.items() if k not in R.KEY_VARS}
        with mock.patch.dict(os.environ, env, clear=True):
            code, _, err = run(["generate", "--out-dir", str(d)])
        self.assertEqual(code, 2)
        self.assertIn("GEMINI_API_KEY", err)
        self.assertFalse(d.exists())

    def test_generate_and_gate_require_an_explicit_out_dir(self):
        for mode in ("generate", "gate"):
            with self.assertRaises(SystemExit):
                with redirect_stderr(io.StringIO()):
                    R.main([mode])

    def test_gate_needs_an_existing_run(self):
        d = self.tmp_run_dir()
        with self.assertRaises(O.OrchestrationError):
            run(["gate", "--out-dir", str(d)])
        self.assertFalse(d.exists() and any(d.iterdir()))


if __name__ == "__main__":
    unittest.main()
