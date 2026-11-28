"""Copia publicable y anonimizada de los logs del experimento original que cita la auditoria (2026-11-28).

Uso, desde la raiz del proyecto:
  python -B -X utf8 reproducibility/original-audit/scripts/publicar_logs_originales.py <usuario_windows> [<forma_corta_8.3>]

Solo LEE ``logs/polybench``, ``logs/probench`` y ``logs/run_evaluation`` (no versionados; no se modifican ni se borran) y escribe
``reproducibility/original-audit/logs-originales/`` y ``ANONIMIZACION_LOGS_SHA256.txt``. Transformaciones:
 1. el nombre de usuario de Windows de las rutas absolutas (forma larga y 8.3) se sustituye por ``<usuario>`` en ficheros de texto;
 2. un nombre de fichero con el caracter privado U+F00D (``stderr.log`` + CR, resto de una ejecucion antigua de Pro con scripts CRLF) se renombra
    a ``stderr.log_CR`` porque no es portable (Windows/GitHub); el contenido no cambia.
Parches (``*.diff``, ``*.patch``) y ``predictions.*`` se copian tal cual (el script se detiene si contuvieran el identificador).
Se niega a sobrescribir una copia existente.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

SOURCES = ["logs/polybench", "logs/probench", "logs/run_evaluation"]
DEST = Path("reproducibility/original-audit/logs-originales")
MANIFEST = Path("reproducibility/original-audit/ANONIMIZACION_LOGS_SHA256.txt")
VERBATIM_SUFFIXES = (".diff", ".patch")
VERBATIM_PREFIXES = ("predictions",)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def portable(name: str) -> str:
    if "" in name:
        name = name.replace("", "_CR")
    if any(ord(c) > 0x7F or c in '<>:"|?*' for c in name):
        sys.exit(f"nombre de fichero no portable sin regla de sustitucion: {name!r}")
    return name


def main(argv) -> int:
    if not argv:
        sys.exit("falta el nombre de usuario de Windows a sustituir")
    if DEST.exists():
        sys.exit(f"ya existe {DEST}: no se sobrescribe")
    lines, modified, renamed, total = [], 0, 0, 0
    for s in SOURCES:
        src = Path(s)
        if not src.is_dir():
            sys.exit(f"falta {src}")
        for p in sorted(x for x in src.rglob("*") if x.is_file()):
            rel = p.relative_to(src)
            new_rel = Path(*[portable(part) for part in rel.parts])
            data = p.read_bytes()
            if p.suffix in VERBATIM_SUFFIXES or p.name.startswith(VERBATIM_PREFIXES):
                if any(n.encode().lower() in data.lower() for n in argv):
                    sys.exit(f"{p} contiene el identificador y debe copiarse tal cual: se detiene")
                out = data
            else:
                text = data.decode("utf-8")
                for n in argv:
                    text = text.replace(n, "<usuario>")
                out = text.encode("utf-8")
            target = DEST / Path(s).name / new_rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(out)
            total += 1
            modified += out != data
            renamed += new_rel != rel
            lines.append(f"{sha(data)}  {'=' if out == data else sha(out)}  {Path(s).name}/{new_rel.as_posix()}"
                         + (f"  (renombrado desde {rel.as_posix()!r})" if new_rel != rel else ""))
    MANIFEST.write_text("sha256_original  sha256_publicado(= sin cambios)  fichero\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for f in DEST.rglob("*.json"):
        json.loads(f.read_text(encoding="utf-8"))
    print(f"copiados {total} ficheros, modificados: {modified}, renombrados: {renamed}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
