"""Lanzador de compatibilidad de PolyBench para el piloto P1 (solo piloto; NO lo usa el experimento principal).

Problema (TI-007): en Windows, ``DockerManager.copy_file_to_container`` (external/SWE-PolyBench/.../docker_utils.py) borra el fichero
temporal en el ``finally`` DENTRO del bloque ``with tempfile.NamedTemporaryFile(..., delete=False)``, con el fichero aun abierto, y lanza
``PermissionError [WinError 32]`` tras un ``put_archive`` correcto. ``run_evaluation`` lo captura como ``test patch apply error`` y el
test patch nunca se aplica.

Intervencion (unica): este lanzador sustituye EN PROCESO ``DockerManager.copy_file_to_container`` por la misma logica que el original
(mismo nombre temporal, misma escritura en modo texto, mismo ``put_archive`` del mismo tar, misma captura de errores y mismo mensaje),
cambiando SOLO el momento del borrado del temporal: despues de cerrarlo. Luego ejecuta, sin modificarlo, ``src/downstream/polybench_runner.py``
con ``runpy`` (``__main__``). No edita ningun fichero del evaluador ni del runner; ``evaluate_predictions`` usa ``ThreadPool`` (mismo
proceso), por lo que la sustitucion alcanza a todas las llamadas.

Uso (raiz, con .venv-polybench): python p1_polybench_launcher.py --instance-id <id> --patch-path <diff> --work-dir <dir>
"""
from __future__ import annotations

import logging
import runpy
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNNER = ROOT / "src" / "downstream" / "polybench_runner.py"
_LOG = logging.getLogger("p1_polybench_launcher")


def _logger():
    try:
        from poly_bench_evaluation.docker_utils import logger          # el mismo logger (loguru) del evaluador
        return logger
    except Exception:                                                  # pragma: no cover - sin el paquete del evaluador
        return _LOG


def fixed_copy_file_to_container(self, content: str, container_filename: str, target_path: str) -> bool:
    """Copia ``content`` al contenedor. Igual que el original salvo el momento de borrar el temporal (despues de cerrarlo)."""
    assert self.container is not None, "Container not created"

    unique_id = f"{int(time.time() * 1000)}_{threading.get_ident()}"
    local_filename = f"temp_{unique_id}_{container_filename}"

    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=local_filename) as tmp_file:
            tmp_name = tmp_file.name
            tmp_file.write(content)
            tmp_file.flush()

        # (el fichero ya esta cerrado)
        try:
            with open(tmp_name, "rb") as f:
                self.container.put_archive(target_path, self._create_tar(container_filename, f.read()))
            return True
        except Exception as e:
            _logger().error(f"Failed to copy file to container: {e}")
            return False
    finally:
        if tmp_name is not None:
            Path(tmp_name).unlink(missing_ok=True)


def install():
    """Sustituye el metodo en la clase del evaluador y devuelve el original (para restaurarlo en pruebas)."""
    from poly_bench_evaluation import docker_utils
    original = docker_utils.DockerManager.copy_file_to_container
    docker_utils.DockerManager.copy_file_to_container = fixed_copy_file_to_container
    return original


def main(argv=None) -> None:
    argv = sys.argv[1:] if argv is None else list(argv)
    install()
    print("[p1-launcher] DockerManager.copy_file_to_container sustituido (borrado del temporal tras cerrarlo); runner original sin modificar", flush=True)
    sys.argv = [str(RUNNER), *argv]
    runpy.run_path(str(RUNNER), run_name="__main__")


if __name__ == "__main__":
    main()
