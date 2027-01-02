"""Wave kit for the PT-BR mass-translation rounds.
Usage:
  python3 wave_kit.py plan <wave_size> <out_prefix>   -> builds ids files for next wave, prints plan JSON
  python3 wave_kit.py validate <payload> <ids_json>   -> full validation of one payload, compact JSON out
  python3 wave_kit.py validate-wave <n1> [n2 ...]     -> validate several agent payloads
  python3 wave_kit.py status                          -> toolkit status summary
"""
import json, re, sys
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'translation-work'
ROUND = WORK / 'round15'
sys.path.insert(0, str(WORK))
from native import is_copy, TOKENS  # noqa: E402

FRENCH_RE = re.compile(r'\b(les|des|une|et\b|dans|avec|pour|au\b|aux\b|votre|vos\b|cette|cet\b|sont|plus|très|vous|nous|chaque|encore|toujours|jamais|rien|chose|davantage|taille|chargeur|flot|canalisez|endurcissez|exploitez|créée|créé|augmente|améliore|permet|réanimer|obscures|gravitationnelle|anomalie|aspire|dégâts|ennemi|énergies|maiseu|pas\b|le\b|est\b|suis|qui\b|quoi|comment|pourquoi|maintenant|aussi|sans\b|peu\b|trop\b|bien\b|déjà|quelque|quelques|beaucoup|vraiment|chez|comme|donc|alors|moment\b|pression|archives|fouille|fouiller|garder|reviens|revenir|pourrez|pourra|pourrais|voulais|voulons|veulent|savent|doivent|étaient|avaient|aurait|auraient|êtes|sommes|étiez|serait|seraient|devrait|devraient|faudra|faudrait|ferait|feront|faites)\b', re.I)

# Proper-noun exception queue: batches/ids held out of agent waves
PROPER_QUEUE_BATCHES = {'batch-0029.jsonl', 'batch-0035.jsonl'}
EXTRA_EXCLUDED_IDS = set()


def load_all():
    manifest = json.loads((WORK / 'translations/manifest.json').read_bytes())
    rows_by_id = {}
    batch_rows = {}
    for batch in manifest['batches']:
        lst = []
        for line in (WORK / 'translations' / batch).read_bytes().decode('utf-8').split('\n'):
            if line.strip():
                r = json.loads(line)
                rows_by_id[r['id']] = r
                lst.append(r)
        batch_rows[batch] = lst
    return manifest, rows_by_id, batch_rows


def plan(wave_size, prefix):
    manifest, rows_by_id, batch_rows = load_all()
    pending_by_batch = {}
    for batch, rows in batch_rows.items():
        if batch in PROPER_QUEUE_BATCHES:
            continue
        pend = [r for r in rows if not r['PTBR'].strip() and r['id'] not in EXTRA_EXCLUDED_IDS]
        if pend:
            pending_by_batch[batch] = pend
    # Order: dialogues (ilstrings/INFO) first, then desc-heavy esm, then strings/dlstrings/txt
    def rank(batch):
        rows = pending_by_batch[batch]
        t = Counter(r['table'] for r in rows)
        info = sum(1 for r in rows if r['key'].startswith('INFO:'))
        desc = sum(1 for r in rows if ':DESC:' in r['key'])
        if t.get('ilstrings', 0) > len(rows) * 0.5 or info > len(rows) * 0.3:
            return (0, -len(rows))
        if t.get('txt', 0) > len(rows) * 0.5:
            return (2, -len(rows))
        if desc > len(rows) * 0.3:
            return (1, -len(rows))
        return (1, -len(rows))  # mixed esm with descriptions
    ordered = sorted(pending_by_batch, key=rank)
    assignments = []
    agent_no = 1
    for batch in ordered[:wave_size]:
        rows = pending_by_batch[batch]
        ids = [r['id'] for r in rows]
        name = f'{prefix}-{agent_no:02d}'
        (ROUND / f'{name}-ids.json').write_bytes(json.dumps(
            {'batch': batch, 'ids': ids}, ensure_ascii=False).encode('utf-8'))
        t = Counter(r['table'] for r in rows)
        cat = 'dialogo' if (t.get('ilstrings', 0) > len(rows) * 0.5 or any(r['key'].startswith('INFO:') for r in rows[:20])) else ('interface' if t.get('txt', 0) > len(rows) * 0.5 else 'descricao')
        assignments.append({'agent': name, 'batch': batch, 'ids': len(ids), 'cat': cat,
                            'tables': dict(t)})
        agent_no += 1
    remaining = sum(len(v) for b, v in pending_by_batch.items() if b not in ordered[:wave_size])
    print(json.dumps({'assignments': assignments, 'assigned': sum(a['ids'] for a in assignments),
                      'batches_left': len(pending_by_batch) - len(assignments),
                      'pending_left_after': remaining}, ensure_ascii=False))


def validate_payload(payload_path, ids_path):
    manifest, rows_by_id, _ = load_all()
    GEN = manifest['generation']
    p = json.loads(Path(payload_path).read_bytes())
    sel = set(json.loads(Path(ids_path).read_bytes())['ids']) if ids_path else None
    updates = p['updates']
    problems = Counter()
    samples_bad = []
    for u in updates:
        row = rows_by_id.get(u['id'])
        if row is None:
            problems['unknown_id'] += 1; continue
        if set(u) != {'id', 'source_fingerprint', 'PTBR'}: problems['shape'] += 1; samples_bad.append((u['id'], 'shape'))
        if u['source_fingerprint'] != row['source_fingerprint']: problems['fingerprint'] += 1
        if not u['PTBR'].strip(): problems['empty'] += 1; samples_bad.append((u['id'], 'empty'))
        elif is_copy(row['FR'], u['PTBR']): problems['copy'] += 1; samples_bad.append((u['id'], 'copy'))
        if TOKENS.findall(row['FR']) != TOKENS.findall(u['PTBR']):
            problems['tokens'] += 1; samples_bad.append((u['id'], 'tokens'))
        if FRENCH_RE.search(u['PTBR']): problems['french'] += 1; samples_bad.append((u['id'], 'french'))
        if sel and u['id'] not in sel: problems['out_of_scope'] += 1
    ids = [u['id'] for u in updates]
    if len(ids) != len(set(ids)): problems['dup_ids'] += 1
    dup_suspicious = 0
    pt_c = Counter(u['PTBR'] for u in updates if u['PTBR'].strip())
    for pt, cnt in pt_c.items():
        if cnt > 1:
            frs = {rows_by_id[u2['id']]['FR'] for u2 in updates if u2['PTBR'] == pt and u2['id'] in rows_by_id}
            if len(frs) > 1:
                dup_suspicious += 1
    return {'updates': len(updates), 'problems': dict(problems), 'dup_suspicious': dup_suspicious,
            'samples_bad': samples_bad[:6]}


def validate_wave(nums):
    out = {}
    for n in nums:
        payload = ROUND / f'{n}-payload.json' if n.startswith('w') or n.startswith('lead') else ROUND / f'agent-{n}-payload.json'
        ids = ROUND / f'{n}-ids.json' if n.startswith('w') or n.startswith('lead') else ROUND / f'agent-{n}-ids.json'
        if not payload.exists():
            out[str(n)] = {'missing': True}
            continue
        out[str(n)] = validate_payload(payload, ids if ids.exists() else None)
    print(json.dumps(out, ensure_ascii=False))


def status():
    sys.path.insert(0, str(WORK))
    from toolkit import Project
    p = Project(ROOT)
    s = p.status()
    keep = {k: s.get(k) for k in ('check', 'entries', 'completed', 'pending', 'kept_original',
                                  'review_candidates', 'stale_exceptions', 'PTBR', 'next_batch')}
    print(json.dumps(keep, ensure_ascii=False))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'plan':
        plan(int(sys.argv[2]), sys.argv[3])
    elif cmd == 'validate-wave':
        validate_wave(sys.argv[2:])
    elif cmd == 'validate':
        print(json.dumps(validate_payload(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None), ensure_ascii=False))
    elif cmd == 'status':
        status()
