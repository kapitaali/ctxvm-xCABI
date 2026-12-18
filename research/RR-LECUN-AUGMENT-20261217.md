# RR-LECUN-AUGMENT-20261217 — research database augmented with Yann LeCun (169 rows; 1,061 → 1,230)

Date: 2026-12-17. Lane: research. Status: DONE — the database at `~/research` was updated, the
datamining outputs were refreshed, and Part III §3.1 has a post-cut note (Version 1.2). This card
and the paper edits are uncommitted (owner to commit). No model call, no spend, no push.

## 1. What was done

- Source sweep (OpenAlex API, 2026-12-17; the same source as the existing corpus): four author
  profiles match Yann LeCun — `A5001226970` (519 works), `A5153612811` (8, NYU), `A5006698096`
  (1, "LeCunYann"), `A5163250037` (1, AT&T). Merging the works lists by OpenAlex work id gave
  **529 unique works**, 1985-01-01 to 2026-12-08 (3 undated); **183 are dated 2021–2026**, the
  window the research database covers.
- PDFs: 183 in-window works → **169 PDFs** (153 direct downloads + 16 recovered via full OpenAlex
  `locations` and arXiv title search). **14 had no obtainable PDF** (publisher/OpenReview 403,
  book chapter/editorial/dataset, no OA location); they are listed in `lecun/lookup-lecun.txt`
  and are not in the database.
- References: `pdftotext -layout` + the original PDF→reference extractor recovered from the prior
  session log (`reference_builder_orig.py`; functions in `refbuild.py`), in the same format as
  the existing database. 169 references; "Abstract not detected" 97/169 (57%) vs 606/1,061 (57%)
  in the pre-existing build; median length 1,525 vs 1,535 chars.
- Merge: `merge_into_research_db.py` (idempotent guard; backup first) inserted 169 rows with
  `name='Yann LeCun'` into `~/research/anthropic-papers-reference.sqlite`.

## 2. Verification

- Backup: `/home/theb/research/anthropic-papers-reference.sqlite.bak-20261217-144200` (2,998,272 B).
- `PRAGMA integrity_check` → ok. Rows **1,061 → 1,230**; distinct `name` values **164 → 165**;
  169 rows `name='Yann LeCun'`, dates 2021-01-01…2026-12-08, 0 empty fields, 0 malformed dates.
  LeCun rows by year: 2021: 7 · 2022: 24 · 2023: 21 · 2024: 23 · 2025: 27 · 2026: 67.
- Datamining regenerated with the fixed script (`python3 datamining.py`, stdlib only, no model
  call): `n_papers` 1,061 → 1,230; `n_scientists` 164 → 165; years 155 / 203 / 253 / 241 / 164 /
  214 (buckets 358 / 494 / 378); top scientist Yann LeCun (169), then Shayne Longpre (48). Both
  outputs are byte-identical: `research/datamining/datamining.json` and the workspace
  `ctxvm-research/datamining-repro/datamining-repro.json` (10,249 B, sha256 `b1dea2b39d5d5d95…`).
- The old 1,061-row JSON is preserved at `research/uncommitted/materials/datamining/datamining.json`
  (10,244 B, sha256 `c533af6f…`), so the 2026-11-19 erratum's byte-identity claim remains
  checkable against that copy.
- Working artefacts (scripts, CSVs, raw OpenAlex pages, staging SQLite, 169 PDFs, lookup):
  `/home/theb/Apps/deepseek-harness/lecun/`; report
  `/home/theb/Apps/deepseek-harness/LECUN-AUGMENT-20261217.md`.

## 3. Paper updated

`research/white-paper-Part-III.md` and `research/white-paper-Part-III.zh.md` — Version 1.2,
17 December 2026. §3.1 gains a "Post-cut corpus update (17 December 2026)" paragraph: the same
SQLite table now holds **1,230 rows and 165 distinct `name` values** after adding 169 Yann
LeCun works (183 works in 2021–2026, 14 without PDF). The build, counts and selection above
refer to the 1,061-row table and are unchanged. The document-control version row records the
change. No other paper text or claim changed.

## 4. Limits and open items

- 14 of 183 in-window works were not added (no obtainable PDF; 7.7%); a DOI-email/Unpaywall
  route is a possible follow-up.
- Only the 2021–2026 window was ingested. The other 346 works (529 − 183) remain only as a list
  in `lecun-works-all.csv`; ingesting them would extend the year range and
  `datamining.py`'s bucket function (`y<=2022` → `2021-22`) would need a fix first.
- Workspace copies were not touched: `ctxvm-research/research/anthropic-papers-reference.sqlite`
  (2,998,272 B, 1,061 rows) and `ctxvm-research/research/white-paper-Part-III*.md` (18 November
  2026). The canonical database is `~/research/anthropic-papers-reference.sqlite`.
- LOG02 row and day-file section are shared files and were not appended; they are owed to the
  review lane / owner.
