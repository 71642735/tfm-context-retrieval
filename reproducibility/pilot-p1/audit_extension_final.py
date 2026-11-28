"""Auditoria final de solo lectura de la extension P1 (2026-11-28): cobertura, duplicados, consistencia, trazabilidad parche->applicability, evidencia en disco y desgloses.

Uso (raiz del proyecto, .venv):  python -B -X utf8 reproducibility/pilot-p1/audit_extension_final.py > reproducibility/pilot-p1/extension-final-audit.txt
No escribe nada ni llama a evaluadores ni a modelos. Lee pilot_p1_runs/ (local, no versionado); sin esa carpeta solo se reproduce la tabla de `python -m pilot_p1.final_table --sample pooled --by-round`."""
import hashlib, json, os, sys, re
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from pilot_p1 import final_table as T

ORI = T.build_rows(); EXT = T.build_extension_rows()
print('original: condiciones', len(ORI), '| ampliacion:', len(EXT))


def app(rows):
    return [r for r in rows if r['applicability_G'] == 'applicable']


for name, rows in (('original', ORI), ('ampliacion', EXT)):
    a = app(rows)
    print(name, 'aplicables (G):', len(a), '| sin resultado:', sum(1 for r in a if not r['outcome']), '| no aplicables:', len(rows) - len(a),
          '| duplicados cond_id:', len(rows) - len({r['cond_id'] for r in rows}))
ALL = [dict(r, sample='original', round=0) for r in ORI] + EXT
A = app(ALL)
print('TOTAL aplicables', len(A), '| con resultado', sum(1 for r in A if r['outcome']), '| pendientes', sum(1 for r in A if not r['outcome']),
      '| cond_id unicos', len({r['cond_id'] for r in A}), '| run_label unicos', len({r['run_label'] for r in A}))

cls, fail, causes = defaultdict(list), [], Counter()
for att in T.discover_attempts(T.EXT_SMOKE_DIR):
    for f in sorted((T.EXT_SMOKE_DIR / att).glob('c[0-9]*.json')):
        rec = json.loads(f.read_bytes().decode('utf-8'))
        if rec.get('classified'):
            cls[rec['cond_id']].append((att, f.name))
        else:
            fail.append((rec['cond_id'], att, f.name))
            e = rec.get('infrastructure_error') or rec.get('unexpected_error') or '?'
            causes[re.sub(r'\d+', 'N', e)[:110]] += 1
print('registros clasificados por condicion (ampliacion): condiciones', len(cls), '| con >1 clasificado:', [c for c, v in cls.items() if len(v) > 1])
print('intentos fallidos de infraestructura:', len(fail), 'en', len({f[0] for f in fail}), 'condiciones; carpetas de intento:', len(T.discover_attempts(T.EXT_SMOKE_DIR)))
for c, n in causes.most_common():
    print('   ', n, 'x', c)
print('condiciones con fallo previo que acabaron clasificadas:', len({f[0] for f in fail if f[0] in cls}), 'de', len({f[0] for f in fail}))

bad = []
final = {**T.final_records(T.SMOKE_DIR, T.ATTEMPT_ORDER), **T.final_records(T.EXT_SMOKE_DIR, T.discover_attempts(T.EXT_SMOKE_DIR))}
exp = {'resolved': 'applied', 'not_resolved': 'applied', 'evaluator_apply_failed': 'not_applied', 'apply_undetermined': 'unknown'}
for r in A:
    rec = final.get(r['cond_id'])
    if not rec:
        bad.append((r['cond_id'], 'sin registro')); continue
    if rec['classified'] != r['outcome']:
        bad.append((r['cond_id'], 'outcome distinto'))
    if exp.get(rec['classified']) != rec.get('apply_status'):
        bad.append((r['cond_id'], 'apply_status %s para %s' % (rec.get('apply_status'), rec['classified'])))
    if rec['classified'] in ('resolved', 'not_resolved') and rec.get('outcome_reported') != rec['classified']:
        bad.append((r['cond_id'], 'outcome_reported distinto'))
    ae = rec.get('apply_evidence') or {}
    if rec['classified'] != 'apply_undetermined' and ae.get('patch_sha256') != r['patch_sha256']:
        bad.append((r['cond_id'], 'sha evidencia != applicability'))
    if rec['classified'] != 'apply_undetermined' and not rec.get('evidence_sufficient', True):
        bad.append((r['cond_id'], 'evidencia insuficiente'))
print('inconsistencias en registros finales:', len(bad))
for b in bad[:15]:
    print('  ', b)

tr = []
for sample, rd in (('original', T.RUN_DIR), ('extension', T.EXT_RUN_DIR)):
    for r in app([x for x in ALL if x['sample'] == sample]):
        d = rd / 'conditions' / r['cond_id']
        ap = json.loads((d / 'applicability.json').read_bytes())
        art = d / ap['input_artifact']
        if not art.is_file() or hashlib.sha256(art.read_bytes()).hexdigest() != ap['patch_sha256']:
            tr.append((r['cond_id'], 'sha del parche en disco != applicability'))
        if not (d / 'generation.json').is_file():
            tr.append((r['cond_id'], 'sin generation.json'))
print('trazabilidad parche->applicability (disco) fallos:', len(tr), tr[:5])

miss = []
for r in app(EXT):
    rec = final[r['cond_id']]
    att = r['attempt']
    lab = rec['run_label']
    src = r['benchmark']
    base = T.EXT_SMOKE_DIR / att
    if src in ('Poly', 'Pro'):
        ok = (base / 'logs' / src.lower() / lab).is_dir() and any(base.glob('runner_%s__*.txt' % r['cond_id']))
    else:
        ok = (base / 'logs' / 'run_evaluation' / lab).is_dir()
    if not ok:
        miss.append((r['cond_id'], src, att))
print('evidencia en disco ausente (ampliacion):', len(miss), miss[:6])


def tab(rows, key):
    out = defaultdict(Counter)
    for r in rows:
        out[key(r)][r['outcome']] += 1
    return out


def show(title, rows, key):
    print('--', title)
    for k, c in sorted(tab(rows, key).items(), key=lambda kv: str(kv[0])):
        n = sum(c.values())
        print('   %-10s n=%-3d resolved=%-3d not_resolved=%-3d evaluator_apply_failed=%-2d apply_undetermined=%-2d' % (
            k, n, c['resolved'], c['not_resolved'], c['evaluator_apply_failed'], c['apply_undetermined']))


EXTA = app(EXT)
ORIA = app(ALL[:36])
for nm, rows in (('AMPLIACION (54)', EXTA), ('ORIGINAL (19)', ORIA), ('AGREGADO (73)', A)):
    print('=====', nm, '| outcome:', dict(Counter(r['outcome'] for r in rows)), '| apply_status:', dict(Counter(r['apply_status'] for r in rows)))
    show('por estrategia', rows, lambda r: r['strategy'])
    show('por benchmark', rows, lambda r: r['benchmark'])
    if nm.startswith(('AMPL', 'AGRE')):
        show('por ronda', rows, lambda r: r['round'] if r['sample'] == 'extension' else 'orig(12)')
print('-- aplicables/generadas por estrategia (G):', {s: (sum(1 for r in ALL if r['strategy'] == s and r['applicability_G'] == 'applicable'), sum(1 for r in ALL if r['strategy'] == s)) for s in ('bm25', 'hybrid', 'semantic')})
print('-- aplicables/generadas por benchmark:', {b: (sum(1 for r in ALL if r['benchmark'] == b and r['applicability_G'] == 'applicable'), sum(1 for r in ALL if r['benchmark'] == b)) for b in ('Verified', 'Poly', 'Pro')})
print('-- evidence_source:', dict(Counter(r['evidence_source'] for r in A)))
print('-- ampliacion evaluator_apply_failed / apply_undetermined:', [(r['cond_id'], r['benchmark'], r['outcome']) for r in EXTA if r['outcome'] in ('evaluator_apply_failed', 'apply_undetermined')])
print('-- original idem:', [(r['cond_id'], r['benchmark'], r['outcome']) for r in ORIA if r['outcome'] in ('evaluator_apply_failed', 'apply_undetermined')])
