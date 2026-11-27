"""Pruebas del lanzador de compatibilidad de PolyBench (TI-007). Solo stdlib: sin Docker, sin red, sin LLM.
Se pueden ejecutar con .venv y con .venv-polybench (las pruebas que necesitan el paquete del evaluador se omiten si no esta)."""
import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import p1_polybench_launcher as L

try:
    from poly_bench_evaluation import docker_utils as DU
except Exception:                                                     # .venv no instala el evaluador de PolyBench
    DU = None


def make_tar(name, content):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo(name=name)
        info.size = len(content)
        tar.addfile(info, io.BytesIO(content))
    return buf.getvalue()


class FakeContainer:
    def __init__(self, error=None):
        self.error, self.calls = error, []

    def put_archive(self, path, data):
        self.calls.append((path, data))
        if self.error:
            raise self.error
        return True


class FakeManager:
    def __init__(self, container):
        self.container = container

    def _create_tar(self, name, content):
        return make_tar(name, content)


class FixedCopy(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        patcher = mock.patch.object(tempfile, "tempdir", self.td.name)       # los temporales de la funcion caen aqui
        patcher.start()
        self.addCleanup(patcher.stop)

    def leftovers(self):
        return [p for p in os.listdir(self.td.name) if p.endswith("patch_test.diff")]

    def test_copy_succeeds_returns_true_and_removes_the_temporary_file(self):
        c = FakeContainer()
        content = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n"
        self.assertTrue(L.fixed_copy_file_to_container(FakeManager(c), content, "patch_test.diff", "/testbed"))
        self.assertEqual(self.leftovers(), [])                                # el temporal se borra (sin PermissionError en Windows)
        (path, data), = c.calls
        self.assertEqual(path, "/testbed")
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            member, = tar.getmembers()
            self.assertEqual(member.name, "patch_test.diff")
            # misma escritura en modo texto que el original (en Windows traduce \n a \r\n): la logica original se conserva
            self.assertEqual(tar.extractfile(member).read(), content.replace("\n", os.linesep).encode())

    def test_put_archive_failure_returns_false_logs_and_still_removes_the_file(self):
        c = FakeContainer(error=OSError("api caida"))
        with mock.patch.object(L, "_logger") as lg:
            ok = L.fixed_copy_file_to_container(FakeManager(c), "x\n", "patch_test.diff", "/testbed")
        self.assertFalse(ok)
        self.assertEqual(self.leftovers(), [])
        lg.return_value.error.assert_called_once()
        self.assertIn("Failed to copy file to container: api caida", lg.return_value.error.call_args[0][0])

    def test_container_not_created_is_asserted_like_the_original(self):
        with self.assertRaises(AssertionError):
            L.fixed_copy_file_to_container(FakeManager(None), "x", "patch_test.diff", "/testbed")
        self.assertEqual(self.leftovers(), [])

    def test_exception_while_writing_still_cleans_up_and_propagates(self):
        class Boom(str):
            pass
        c = FakeContainer()
        with mock.patch("tempfile.NamedTemporaryFile", side_effect=OSError("disco")):
            with self.assertRaises(OSError):                                  # como el original, el error de escritura se propaga
                L.fixed_copy_file_to_container(FakeManager(c), "x", "patch_test.diff", "/testbed")
        self.assertEqual((c.calls, self.leftovers()), ([], []))

    @unittest.skipIf(DU is None, "paquete del evaluador de PolyBench no disponible en este entorno")
    @unittest.skipUnless(os.name == "nt", "el defecto original solo se manifiesta en Windows")
    def test_original_raises_permission_error_on_windows_and_fixed_does_not(self):
        c = FakeContainer()
        mgr = FakeManager(c)
        mgr.container = c
        with self.assertRaises(PermissionError):                              # defecto original (TI-007)
            DU.DockerManager.copy_file_to_container(mgr, "x\n", "patch_test.diff", "/testbed")
        self.assertEqual(len(c.calls), 1)                                     # el put_archive ya se habia hecho
        self.assertTrue(L.fixed_copy_file_to_container(mgr, "x\n", "patch_test.diff", "/testbed"))


class Launcher(unittest.TestCase):
    @unittest.skipIf(DU is None, "paquete del evaluador de PolyBench no disponible en este entorno")
    def test_install_replaces_only_that_method_and_returns_the_original(self):
        original = DU.DockerManager.copy_file_to_container
        try:
            returned = L.install()
            self.assertIs(returned, original)
            self.assertIs(DU.DockerManager.copy_file_to_container, L.fixed_copy_file_to_container)
        finally:
            DU.DockerManager.copy_file_to_container = original

    def test_main_runs_the_unmodified_runner_as_main_with_the_given_arguments(self):
        with mock.patch.object(L, "install") as inst, mock.patch("runpy.run_path") as run, mock.patch("sys.argv", ["x"]):
            L.main(["--instance-id", "t1", "--patch-path", "p.diff", "--work-dir", "w"])
            import sys
            self.assertEqual(sys.argv, [str(L.RUNNER), "--instance-id", "t1", "--patch-path", "p.diff", "--work-dir", "w"])
        inst.assert_called_once()
        run.assert_called_once_with(str(L.RUNNER), run_name="__main__")
        self.assertEqual(L.RUNNER, Path(L.ROOT) / "src" / "downstream" / "polybench_runner.py")


if __name__ == "__main__":
    unittest.main()
