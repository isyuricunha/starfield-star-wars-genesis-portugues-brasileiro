# AGENT TRANSLATION INSTRUCTIONS (read this file FIRST, completely)

You are translating part of the Starfield mod "Star Wars Genesis" from French (FR) to Brazilian Portuguese (PT-BR). You are one of several parallel agents; each owns a specific set of entry IDs. Work ONLY on your assigned IDs.

## 0. Verify the workspace
`cd /home/ubuntu/ella-repos/starfield-star-wars-genesis-portugues-brasileiro && pwd -P && git branch --show-current` (must be main).

## 1. Mandatory reading (before translating anything)
- `translation-work/docs/glossario-ptbr.md` — terminology is LAW.
- `translation-work/docs/diretrizes-de-traducao.md` — style rules per text type.

## 2. Hard rules (violations get your payload rejected)
1. **NEVER return the French text as PTBR** — not byte-identical, not with tweaked spaces/case/NBSP. If a string must remain identical (proper noun, canonical term like stormtrooper, abbreviation like CRIT), SKIP that id (omit from payload) and list it with the reason. You cannot register exceptions.
2. **100% Brazilian Portuguese.** ZERO French words inside PTBR. No macaronic sentences like "Une drogue étrange que dá energia". After EVERY block, run the French self-scan (section 5) and rewrite flagged rows BEFORE saving.
3. **Preserve tokens exactly**: `<Alias=...>`, `<Global=...>`, `{0}`, `{1}`, `%d`, `%s`, `%f`, URLs, `||`, control chars. The validator compares the token sequence FR vs PTBR and rejects differences.
4. **Line-break convention**: copy FR's convention exactly. If FR uses literal backslash-n (`\n` as two characters), PTBR uses literal `\n`. If FR uses real newlines, PTBR uses real `\n`. If FR uses real `\r\n`, PTBR uses real `\r\n`. Same for `\t`.
5. **Percentages**: copy the number+space+% exactly as FR writes it (FR uses `10\u00a0%`). When FR reads "N % de ...", phrase PT as "N % de ..." (same wording after %) so printf-like tokens still match.
6. **URL-glued text**: if FR has a word glued right after a URL (e.g. `http://x.\n\nErreur`), SKIP the row (validator limitation) and list it.
7. **Independent rows**: translate each row from ITS OWN FR. Never copy another row's translation. Exception: rows whose FR text is IDENTICAL to another row SHOULD get the identical PTBR (legitimate repetition, e.g. perk ranks, repeated UI labels).
8. Missing context / genuinely ambiguous: SKIP the row and explain in your summary.
9. Never retype ids or source_fingerprint by hand — read them from the batch file with code.

## 3. Canonical names (keep as-is)
Tatooine, Coruscant, Geonosis, Nar Shaddaa, Mandalore, Dantooine, Kashyyyk, Naboo, Mustafar, Endor, Alderaan, Sullust, Dathomir, Kuat, Malastare, Batuu, Manaan, Lothal, Taris, Mon Calamari, Gallofree, Sienar, Kuat Drive Yards, Hutt(s), Huttese, Jedi, Sith, Mandalorian, droide, blaster, beskar, Durasteel/durasteel, Colossus, Constellation, Ryujin, Freestar, Ecliptic, Sanctum Universum, Círculo das Luzes (translate "Cercle des Lumières" as this), ND-5, SY-920, Solomon Coe, Sebastian Banks, Géonosis→Geonosis (drop the accent), Vae Victis, Jinan Sith, Nas Choka, Vashti, Dreshdae, Veth'aal, Ka'dic, Imogene Salzo, Ularu, Masako, Naeva, Sieghart, Lieutenant Toft, Lt. Toft, Sereia das Estrelas (Sirène des étoiles → translate), Diabos Ardentes (Diables ardents → translate).

## 4. Your inputs (given in your task message)
- Batch file: `translation-work/translations/<batch>.jsonl` (JSONL rows: id, source_file, table, key, row, FR, PTBR, source_fingerprint, sometimes context)
- Selected IDs file: `translation-work/round15/<agent>-ids.json` ({"batch": ..., "ids": [...]}) — translate ONLY these ids, and ONLY while PTBR is still empty.

## 5. Mandatory French self-scan (run after EVERY translation block)
```python
import re
FRENCH_RE = re.compile(r'\b(les|des|une|et\b|dans|avec|pour|au\b|aux\b|votre|vos\b|cette|cet\b|sont|plus|très|vous|nous|chaque|encore|toujours|jamais|rien|chose|davantage|taille|chargeur|flot|canalisez|endurcissez|exploitez|créée|créé|augmente|améliore|permet|réanimer|obscures|gravitationnelle|anomalie|aspire|dégâts|ennemi|énergies|maiseu)\b', re.I)
# for each row: hits = FRENCH_RE.findall(pt); if hits -> REWRITE the row
```
Also self-check: `sys.path.insert(0,'translation-work'); from native import is_copy, TOKENS` — require `is_copy(FR, PTBR) == False` and `TOKENS.findall(FR) == TOKENS.findall(PTBR)` for every row before writing it to progress.

## 6. Output payload
`translation-work/round15/<agent>-payload.json`, exactly:
```json
{"generation": "a44a35b9ef8b174e15049e457b55a9696fb9429d61ac322316c2188642c2a811",
 "expected_count": N,
 "updates": [{"id": "...", "source_fingerprint": "...", "PTBR": "..."}, ...]}
```
Only translated rows; N == len(updates).

## 6. Language quality (MANDATORY)
- PT-BR **with correct accents** — não, você, está, então, até, já, só, ação. A payload with unaccented text (nao, voce, facil) is rejected wholesale.
- Natural Brazilian Portuguese, no literal calques. Match register (casual dialogue = casual PT-BR).
- Canonical terms from `translation-work/docs/glossario-ptbr.md`. Notably:
  - "Aube écarlate" / "Crimson Dawn" = **Aurora Escarlate**
  - Keep proper nouns as-is (Nar Shaddaa, Geonosis, Tahir...).
  - "droïde" = "droide"; "holo-livres" = "hololivros".
- French scan BEFORE saving each row: no French words may survive (le, la, les, des, une, vous, nous, avec, pour, dans, est, c'est, qu'il, mais, alors, très...). If the FR itself contains a foreign/alien phrase that must stay (Huttese, Vong language), skip that row with reason.

## 7. Process
- Use execute_code/terminal to read/write files. Translate in blocks of at most 60 rows per response.
- **ANTI-DESLINHAMENTO (crítico):** mantenha SEMPRE um dict {id: PTBR}. Ao ler um bloco, mantenha o id colado ao FR dele (iterar `for r in rows:` e traduzir `r['FR']` escrevendo em `d[r['id']]`). Nunca traduza por posição/ordem de lista separada. Antes de salvar o progresso, o script de montagem DEVE reler o batch e conferir que cada (id, FR, PTBR) do payload corresponde à MESMA linha — se você usou d[r['id']], isso é automático.
- Persist progress incrementally: `translation-work/round15/<agent>-progress.jsonl`, one JSON object per line {"id": "...", "PTBR": "..."} — only rows that PASS the French self-scan.
- At the end, assemble the payload with a script that joins progress with the batch rows (id + source_fingerprint), runs the final validation (non-empty, is_copy False, TOKENS equal, French scan zero hits), writes the payload, and prints a summary.

## 8. Forbidden
Modify the batch file; run toolkit apply/sanitize/build; git commit/push; touch other agents' files. The lead applies payloads.

## 9. Return (compact English summary)
batch, selected count, translated, skipped with grouped reasons, 5 sample pairs (FR -> PT), French-scan rewrite count, questions, payload path.
