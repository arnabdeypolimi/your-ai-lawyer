# Evaluation

Two checks: is the right law text found (retrieval), and are answers and contract
findings correct (answer eval). Retrieval runs without an LLM; the answer eval is done by
hand once per release.

## Gold questions (`gold_questions.jsonl`)

One JSON object per line:

```json
{"id": "q001", "area": "rental", "question": "¿Cuánta fianza hay que entregar…?",
 "expected": [{"identifier": "BOE-A-1994-26003", "article": "36", "evidence": "fianza en metálico en cantidad equivalente a una mensualidad de renta"}]}
```

- `expected` lists acceptable answers; a result matching any of them counts.
- `evidence` is a phrase that must appear in that article's current text, and in no other article of that law (except the item's other accepted answers). It ties the expected
  answer to the law as written, so a reform that moves or rewrites the rule makes the item fail.
- Questions are in Spanish, because local search matches poorly across languages.

Verify every item against `legalize-es` (also run by `pytest` when the submodule is checked out):

```bash
uv run python -m eval.check_gold            # exit 1 on any failure
uv run python -m eval.check_gold --suggest  # for a failure, list articles that contain the phrase
```

**Limits.** The check proves the cited article exists and contains the phrase. It does not
prove the article is the best or only answer. A person with legal training has not reviewed
the set yet (PLAN.md decision D3). The set has 71 questions; the plan targets 100, with
more regional items (2 today, target 10).

## Retrieval eval

Needs a built index (`/index`).

```bash
uv run python -m eval.run_retrieval                  # score table by area
uv run python -m eval.run_retrieval --misses         # also list questions whose article is not in the top 10
uv run python -m eval.run_retrieval --json out.json  # per-question rows
```

- `law@k`: the expected law appears in the top k results.
- `article@k`: the expected law **and article** appear in the top k.
- Search asks the index for 10 raw hits and then merges hits from the same law and article, so `@10` means "within the first 10 raw hits" and a list can be shorter than 10.
- A gold law that is not in the index is listed and left out of the scores: it is a data gap, not a search miss. An empty index stops the run.

### Results

| Version | Index | law@1 | law@5 | law@10 | article@1 | article@5 | article@10 |
|---|---|---|---|---|---|---|---|
| v0.2.0 (old parser) | n/a | not measured | | | ≤ 0.04 | ≤ 0.04 | ≤ 0.04 |
| v0.4.0 (2026-12-10) | raw, Spain, 655,519 docs | 0.09 | 0.25 | 0.32 | 0.04 | 0.10 | 0.11 |
| BM25 + law title + prior (2026-12-10) | raw, Spain, 685,216 docs, English vectors unweighted | 0.34 | 0.63 | 0.69 | 0.17 | 0.39 | 0.49 |
| BM25 + multilingual-e5-small, fused (2026-12-10) | raw, Spain, 685,216 docs | 0.44 | 0.72 | 0.78 | 0.31 | 0.56 | 0.66 |

The v0.4.0 row used vector search only, with ChromaDB's default English model. On a 1,678-law
sample (all gold laws, the laws that beat them in that run, and random laws), keyword search scored
article@10 0.56, multilingual-e5-small vectors 0.78, and both fused 0.82. The rank and in-force
prior was chosen while looking at these questions and adds about 0.02; the other changes have no
parameters tuned on them.

On the full index the fused search is weakest on civil questions (article@1 0.09): the Código
Civil competes with many regional and sectoral laws that use the same words. Re-embedding Spain
(685,216 docs) took 4 h 41 min on a laptop CPU.

The v0.2.0 bound comes from the parser alone: only 3 of the 71 expected articles were
indexed as articles, so no search could have returned the rest with an article number.

## Answer eval (manual, once per release)

1. Pick 20 gold questions across areas (same 20 each release; list them in the release notes).
2. Run `/qa <question>` for each.
3. For every citation in the answer, record:
   - **exists**: the law and article exist (`/search` or the BOE link). Target 100%.
   - **supports**: the cited article supports the claim it is attached to.
4. Grade the answer as correct, partly correct, or wrong against the expected article text.
5. Record the counts in the results table above with the release version.

Contract findings are graded the same way on the contract set below.

## Rule eval (`contracts/`, `run_rules.py`)

`contracts/<name>/contract.txt` is a synthetic Spanish lease, one passage per blank-line block,
numbered from 1. `expected.json` lists the rule flags that should fire (`rule`, `passage`) and,
for some contracts, facts the extractor should read. No index or LLM is needed:

```bash
uv run python -m eval.run_rules
```

A rule finding counts as correct when its rule and passage match an expected flag. The release
gate is precision ≥ 95% (`tests/test_contract_rules.py` enforces it on the whole set).

- `01`–`20` were written together with the rules, so they test the rules' intent, not how well
  they generalise.
- `h01`–`h12` were written by a separate agent that saw only `docs/rules/lau.md` and the LAU
  text, not the code. Their first run is the honest number; the misses were then fixed (heading-only
  sentences such as "Fianza." split from their clause, landlord labels such as "LA PROPIEDAD",
  "residencia habitual", IPC wording, a minimum-stay clause), so they are no longer held out.

### Results

| Version | Set | Precision | Recall |
|---|---|---|---|
| v0.4.0 dev | `h01`–`h12`, first blind run | 100% (4/4) | 40% (4/10) |
| v0.4.0 dev | all 32, after fixes | 100% (23/23) | 100% (23/23) |

A code review then found wordings no contract covered (for example "sociedad de gananciales" read as
a company landlord, "se actualizará anualmente" read as yearly advance rent). Each is now a regression
test in `tests/test_contract_rules.py`; the 32 contracts still score 100% / 100%.

All contracts are synthetic. Before relying on the numbers, add real (anonymised) leases, written
by someone who has not read the rule code, and record their first run here.
