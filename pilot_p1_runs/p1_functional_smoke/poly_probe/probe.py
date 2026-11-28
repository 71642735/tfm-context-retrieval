"""Sonda diagnostica de PolyBench (TI-007): reproduce, con el SDK de Docker sobre Podman, los pasos de
``DockerManager.apply_patch_to_container`` (test patch) con una imagen local, y registra lo que el evaluador oculta tras
``test patch apply error``. No evalua ningun parche del modelo; no modifica el evaluador; elimina solo su contenedor temporal.
Uso (raiz):  $env:PYTHONUTF8='1'; .\\.venv-polybench\\Scripts\\python.exe pilot_p1_runs/p1_functional_smoke/poly_probe/probe.py
"""
import csv
import glob
import json
import shutil
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
import docker
from poly_bench_evaluation.docker_utils import DockerManager

IMAGE = "polybench_python_keras-team__keras-18871"          # imagen local ya descargada
NAME = f"p1probe_{int(time.time())}"
LOG = []


def log(key, value):
    LOG.append({"k": key, "v": value})
    print(f"[{key}] {value}", flush=True)


def free_gb():
    return round(shutil.disk_usage("C:/").free / 2**30, 2)


csv.field_size_limit(10 ** 9)
dataset = glob.glob(str(ROOT / "pilot_p1_runs/p1_functional_smoke/remaining5_retry5/logs/poly/*c09-e1c6ef43-hybrid-E1-r5/dataset.csv"))[0]
row = next(csv.DictReader(open(dataset, encoding="utf-8", newline="")))
test_patch = row["test_patch"]
log("disco_libre_gb_inicio", free_gb())
if free_gb() < 3.0:
    sys.exit("DISCO < 3 GB")

client = docker.from_env(timeout=720)                        # igual que polybench_runner.py
dm = DockerManager(image_id=IMAGE, delete_image=False, client=client)
exec_ids = []
orig_create = client.api.exec_create


def rec_create(*a, **k):
    r = orig_create(*a, **k)
    exec_ids.append(r["Id"])
    log("exec_create", {"cmd": k.get("cmd", a[1] if len(a) > 1 else None), "kwargs": {x: y for x, y in k.items() if x != "cmd"}, "id": r["Id"]})
    return r


client.api.exec_create = rec_create
container = None
try:
    log("imagen_local", bool(dm.check_image_local(IMAGE)))
    try:
        workdir = dm._get_workdir_from_image()
        log("workdir_de_la_imagen", workdir)
    except Exception as exc:
        log("EXCEPCION_get_workdir", f"{type(exc).__name__}: {exc}")
        raise
    # igual que create_container(), solo cambia el nombre (unico, para no chocar con contenedores del evaluador)
    container = client.containers.create(image=IMAGE, detach=True, tty=True, working_dir=workdir, name=NAME, command="tail -f /dev/null")
    container.start()
    dm.container = container
    log("contenedor_temporal", {"name": NAME, "id": container.id[:12]})

    orig_put = container.put_archive

    def rec_put(path, data):
        r = orig_put(path, data)
        log("put_archive", {"path": path, "bytes": len(data), "resultado": r})
        return r

    container.put_archive = rec_put
    try:
        ok = dm.copy_file_to_container(test_patch, "patch_test.diff", workdir)         # codigo real del evaluador (escritura en modo texto)
        log("copy_file_to_container", ok)
    except Exception as exc:                                                           # el evaluador la captura como 'test patch apply error'
        log("EXCEPCION_copy_file_to_container", f"{type(exc).__name__}: {exc}")
        log("nota", "put_archive ya se ejecuto antes de la excepcion; la sonda continua con el fichero copiado para comprobar el resto de pasos")

    def run(cmd, **kw):
        t0 = time.time()
        try:
            r = container.exec_run(cmd=cmd, workdir=workdir, user="root", **kw)
        except Exception as exc:
            log("EXCEPCION_exec_run", {"cmd": cmd, "error": f"{type(exc).__name__}: {exc}"})
            raise
        out = r.output.decode("utf-8", errors="replace") if isinstance(r.output, bytes) else r.output
        log("exec_run", {"cmd": cmd, "exit_code": r.exit_code, "exit_code_repr": repr(r.exit_code), "segundos": round(time.time() - t0, 2),
                         "output": out[:1500]})
        if r.exit_code is None and exec_ids:
            log("exec_inspect_porque_exit_code_None", client.api.exec_inspect(exec_ids[-1]))
        return r

    run("sh -c 'exit 0'")                                                              # control: comando trivial
    run("sh -c 'exit 3'")                                                              # control: codigo de salida distinto de 0
    run(f"sh -c \"grep -c $'\\r' {workdir}/patch_test.diff; head -c 120 {workdir}/patch_test.diff | od -c | head -3\"")
    r1 = run(f"git apply -v --ignore-whitespace --reject {workdir}/patch_test.diff")
    applied = r1.exit_code == 0
    if r1.exit_code != 0:
        r2 = run(f"patch --batch --fuzz=5 -p1 -f -i {workdir}/patch_test.diff")
        applied = r2.exit_code == 0
    log("el_evaluador_consideraria_aplicado", applied)
    run("git status --short")
    run("git diff --stat")
    run("git rev-parse HEAD")
except Exception as exc:
    log("EXCEPCION_sonda", f"{type(exc).__name__}: {exc}")
    log("traceback", traceback.format_exc()[-1500:])
finally:
    if container is not None and container.name == NAME:                               # solo el contenedor de la sonda
        try:
            container.stop(timeout=10)
            container.remove()
            log("contenedor_temporal_eliminado", NAME)
        except Exception as exc:
            log("EXCEPCION_limpieza", f"{type(exc).__name__}: {exc}")
    log("disco_libre_gb_fin", free_gb())
    (OUT / "probe_result.json").write_text(json.dumps(LOG, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
