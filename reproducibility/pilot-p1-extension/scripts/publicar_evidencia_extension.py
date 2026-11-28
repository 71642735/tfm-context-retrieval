"""Copia publicable y anonimizada de la evidencia de la ampliacion de P1 (2026-11-28), con el mismo criterio que la muestra original.

Uso, desde la raiz del proyecto (con la evidencia local en ``pilot_p1_runs/``):
  python -B -X utf8 reproducibility/pilot-p1-extension/scripts/publicar_evidencia_extension.py <usuario_windows> [<forma_corta_8.3>]

Solo LEE los originales (``pilot_p1_runs/``; no se modifican ni se borran) y escribe ``reproducibility/pilot-p1-extension/{generation,functional}`` y
``ANONIMIZACION_SHA256.txt``. Unica transformacion: el nombre de usuario de Windows de las rutas absolutas (forma larga y 8.3) se sustituye por
``<usuario>`` en los ficheros de texto. Parches (``*.diff``, ``*.patch``), respuestas del modelo, prompts, ``predictions.json``, ``dataset.csv`` e informes
oficiales se copian TAL CUAL (el script se detiene si alguno contuviera el identificador). Se niega a sobrescribir una copia existente.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

SOURCES = {
    "generation": Path("pilot_p1_runs/p1_run_extension_50"),
    "generation_logs": Path("pilot_p1_runs/p1_extension_logs"),
    "functional": Path("pilot_p1_runs/p1_extension_functional"),
}
DEST = Path("reproducibility/pilot-p1-extension")
VERBATIM_SUFFIXES = (".diff", ".patch")
VERBATIM_NAMES = ("predictions.json", "dataset.csv", "response.txt", "prompt.txt")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv) -> int:
    if not argv:
        sys.exit("falta el nombre de usuario de Windows a sustituir")
    needles = [a for a in argv if a]
    for name, src in SOURCES.items():
        if not src.is_dir():
            sys.exit(f"falta la evidencia local {src}")
        if (DEST / name).exists():
            sys.exit(f"ya existe {DEST / name}: no se sobrescribe")
    lines, modified, total = [], 0, 0
    for name, src in SOURCES.items():
        for p in sorted(x for x in src.rglob("*") if x.is_file()):
            rel = p.relative_to(src)
            data = p.read_bytes()
            verbatim = p.suffix in VERBATIM_SUFFIXES or p.name in VERBATIM_NAMES
            if verbatim:
                if any(n.encode().lower() in data.lower() for n in needles):
                    sys.exit(f"{p} contiene el identificador y debe copiarse tal cual: se detiene")
                out = data
            else:
                text = data.decode("utf-8")
                for n in needles:
                    text = text.replace(n, "<usuario>")
                out = text.encode("utf-8")
            target = DEST / name / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(out)
            total += 1
            modified += out != data
            lines.append(f"{sha(data)}  {'=' if out == data else sha(out)}  {name}/{rel.as_posix()}")
    (DEST / "ANONIMIZACION_SHA256.txt").write_text(
        "sha256_original  sha256_publicado(= sin cambios)  fichero\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for f in DEST.rglob("*.json"):
        json.loads(f.read_text(encoding="utf-8"))
    for f in DEST.rglob("*.jsonl"):
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                json.loads(ln)
    print(f"copiados {total} ficheros, modificados por anonimizacion: {modified}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
