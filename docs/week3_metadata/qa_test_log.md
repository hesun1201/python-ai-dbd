# Week 3/4 QA Test Log — Gap Analysis & Retrieval Optimization

> **Last updated at v5 (Week 4 Cut 1 complete)**

## Gap Status — All Resolved ✅

| Gap | Status | Version |
|---|---|---|
| A — Q5 retrieval miss (chunk dilution) | ✅ FIXED | v2 |
| B — Total Comp scope (bonus excluded) | ✅ FIXED | v4 |
| C — `ename` uniqueness constraint | ✅ FIXED | v4 |
| D — Rule 3 scope (dept vs company-wide) | ✅ FIXED | v4 |
| E — "average commission" ambiguity | ✅ FIXED | v4 |
| F — Over-conservative INSUFFICIENT CONTEXT | ✅ FIXED | v3 |

**Gap 关闭窗口：v1 → v4（4 个迭代，单变量纪律）。**

## Optimization Layer Progress (Week 4)

| Cut | Layer | Change | v# | Result | Verdict |
|---|---|---|---|---|---|
| 1 | Retrieval | Hybrid retrieval: vector + full-text with RRF (k=60) | v5 | 8/8 PASS, 0 regressions | **Neutral** — implementation correct, but 12-chunk corpus + strong bge-m3 means vector top-4 already clean; no new chunk inclusions on 8 eval questions OR 6 exact-token diagnostics |
| 2 | Ranking | LLM-as-reranker (DeepSeek) | — | pending | pending |

**当前评测基线：v5（8/8 PASS, hybrid retrieval active, no regression）。**

## Next Action

- **Cut 2 (v6)**: LLM-as-reranker — insert `rerank_chunks()` between `retrieve_chunks` and `generate_answer`.
  - Single variable: ranking layer only (retrieval unchanged from v5).
  - Success metric: does reranker reorder fused candidates such that more relevant chunk enters top 3–4?
  - If neutral too: **retrieval ceiling confirmed on 12-chunk corpus** → proceed to Week 4 Cut 3 (permission isolation) / Week 5 (Text-to-SQL prompt injection).

---

# Week 3 QA Test Log — Gap Analysis (v1)

## Test Setup
- Document: `docs/week3_metadata/metadata_spec_en.md` (3334 chars, 6 chunks)
- Retriever: pgvector `<=>` cosine, top_k=3
- LLM: deepseek-chat, temperature=0.0

## Per-Question Results
| # | Question | Verdict | Notes |
|---|---|---|---|
| 1 | How do I join emp and bonus? | PASS | Cited Rule 1 exactly |
| 2 | Bonus of SMITH? | PARTIAL | Gave SQL; didn't mention `bonus` is append-only historical ledger |
| 3 | Average commission? | PASS | Cited Rule 2, correctly refused numeric answer |
| 4 | Headcount per department? | PASS | Cited Rule 3 + Rule 4 |
| 5 | List OPERATIONS employees? | FAIL | **Gap A** — see below |
| 6 | dept 20 total comp? | PASS | Used COALESCE(comm,0)+sal, correctly noted Rule 3 not applicable |
| 7 | CEO of dept 50? | PASS | Explicit INSUFFICIENT CONTEXT, no hallucination |
| 8 | 总收入（中文）? | PASS+ | Cited Rule 2; exposed Gap B |

## Identified Context Gaps

### Gap A — Q5 Retrieval Miss (CONFIRMED: Retrieval Gap)
- **Question**: "List all employees in OPERATIONS department."
- **Symptom**: LLM gave SQL without warning that OPERATIONS currently has no employees.
- **Root Cause**: `metadata_docs` top 3 chunks retrieved were §3 Enumerations, §2 Core Tables, §5 Join Paths. **§4 Pitfalls (containing Rule 4) was NOT retrieved.**
- **Why**: Chunk §4 is 1311 chars containing 4 distinct rules (Rule 1-4). Its embedding is an average of 4 topics → diluted → low similarity to a single-topic question about OPERATIONS.
- **Fix Applied**: Split each Rule into its own chunk (as H3 subsection); update `split_markdown` regex from `^## ` to `^#{2,3} `. Re-ingest and re-test.
- **Status**: [ ] Fixed / [ ] Verified

### Gap B — "Total Compensation" scope undefined (Document-level gap, exposed by Q8)
- **Symptom**: Q8 (Chinese) asked "总收入怎么算". LLM correctly gave `sal + COALESCE(comm,0)` but explicitly said the doc does not define whether `bonus` is included.
- **Fix**: Add explicit definition in `metadata_spec_en.md`:
  > **Definition — Total Compensation**: Total Compensation = `sal + COALESCE(comm, 0)`. It DOES NOT include `bonus` (append-only historical ledger, not part of recurring compensation). If a user asks about "total package including bonus", respond with INSUFFICIENT CONTEXT.
- **Status**: [ ] TODO

### Gap C — `ename` uniqueness as join key (DBA-perspective latent bug)
- **Symptom**: Rule 1 mandates `emp.ename = bonus.ename` as join key, but the doc never states `ename` is unique. If duplicate names exist, the join produces a cartesian product.
- **Fix**: Add join constraint in §5 Join Paths:
  > **Constraint**: `emp.ename` is assumed unique for join purposes. Verify with `SELECT ename, COUNT(*) FROM emp GROUP BY ename HAVING COUNT(*) > 1` before production use.
- **Status**: [ ] TODO

### Gap D — Rule 3 scope ambiguity
- **Symptom**: Rule 3 says exclude PRESIDENT from "department headcount". But what about **company-wide headcount**? And what is PRESIDENT's `deptno`? Doc doesn't say.
- **Fix**: Clarify Rule 3 scope; add PRESIDENT's deptno note.
- **Status**: [ ] TODO

# Week 3 QA Test Log — Gap Analysis (v2)

## Test Setup — v2 (current)
- Document: `docs/week3_metadata/metadata_spec_en.md`
- Chunks: 12 (H2+H3 split + empty-chunk merge)
- Retriever: pgvector `<=>` cosine, top_k=4
- LLM: deepseek-chat, temperature=0.0
- Previous baseline: v1 (6 chunks, top_k=3)

## Per-Question Results — v2
| # | Question | Verdict | Delta vs v1 | Notes |
|---|---|---|---|---|
| 1 | join emp & bonus | PASS | 持平 | |
| 2 | SMITH bonus | PASS+ | ↑ | 现在引用 append-only 台账 |
| 3 | avg commission | PASS | 持平 + 新暴露 Gap E | LLM 指出 amount vs rate 未区分 |
| 4 | headcount per dept | PASS+ | ↑ | LEFT JOIN 写法更规范 |
| 5 | OPERATIONS emps | **PASS** | ↑↑ **Gap A FIXED** | 先说"零员工"再给 SQL |
| 6 | dept 20 total comp | **FAIL** | ↓ **Gap F NEW** | 过度拒绝，连 SQL 都不给 |
| 7 | CEO of dept 50 | PASS | 持平 | |
| 8 | 总收入（中文） | **PARTIAL** | ↓ **Gap B (Retrieval)** | 没提 bonus 边界，bonus chunk 未命中 |

## Gaps

### Gap A — Q5 Retrieval Miss — FIXED ✅
- **v1 symptom**: §4 (1311 chars, 4 rules) diluted → Rule 4 not retrieved → LLM gave SQL without warning.
- **v1 root cause**: Retrieval Gap (chunk dilution).
- **Fix applied**: §4 split into H3 subsections; regex `^## ` → `^#{2,3} `; top_k 3 → 4; empty-chunk merge.
- **v2 result**: Q5 now states "OPERATIONS has no employees" BEFORE giving SQL. PASS.

### Gap B — "Total Compensation" scope undefined — OPEN (Retrieval Gap, CONFIRMED)
- **v2 symptom**: Q8 (Chinese "总收入") didn't mention bonus scope.
- **v2 diagnosis**: Q8's top 4 retrieved chunks were Rule 2, Rule 3, §2.1 emp, §3 Enumerations. **`id=4 (### 2.3 bonus)` NOT in top 4** → Retrieval Gap (not Utilization Gap).
- **Fix strategy** (IMPORTANT): Do NOT create a new section. **Append the definition directly into Rule 2** (Rule 2 is already Q8's top-1 chunk — one hit, double payoff):
  > **Total Compensation Definition**: Total Compensation = `sal + COALESCE(comm, 0)`. **It DOES NOT include `bonus`** (append-only historical ledger, not part of recurring compensation). If a user asks about "total package including bonus", respond with INSUFFICIENT CONTEXT.
- **Status**: [ ] TODO

### Gap C — `ename` uniqueness as join key — OPEN
- **Fix**: Add to §5 Join Paths:
  > **Constraint**: `emp.ename` is assumed unique for join purposes. Verify with `SELECT ename, COUNT(*) FROM emp GROUP BY ename HAVING COUNT(*) > 1`.
- **Status**: [ ] TODO

### Gap D — Rule 3 scope (department vs company-wide) — OPEN
- **Fix**: Amend Rule 3 itself to state: "This applies to per-department headcount. For company-wide headcount, PRESIDENT is counted as 1." Also note PRESIDENT's deptno (typically 10 per Scott schema).
- **Status**: [ ] TODO

### Gap E — "average commission" ambiguous (amount vs rate) — OPEN
- **v2 symptom**: Q3 LLM explicitly flagged the ambiguity.
- **Fix**: Append to Rule 2 (same chunk as Gap B fix — combined edit):
  > **Disambiguation**: "average commission" means "average commission **amount**". Use `AVG(comm)` (auto-excludes NULL). If user explicitly says "commission **rate**", respond with INSUFFICIENT CONTEXT (no rate column in schema).
- **Status**: [ ] TODO

### Gap F — Over-conservative INSUFFICIENT CONTEXT (Q6 regression) — OPEN (Prompt-level, NOT document)
- **v2 symptom**: Q6 refused to give SQL even though rule is clear in doc.
- **Root cause**: Prompt says "If the documentation does not contain the answer, say INSUFFICIENT CONTEXT". LLM judged "no actual data" = "doc doesn't contain answer" → skipped SQL generation.
- **Fix** (in `services/rag_qa.py` prompt): Add clarification:
  > When the answer requires actual data rows that are not in the documentation:
  > - STILL provide the SQL that would compute the answer
  > - THEN state "INSUFFICIENT CONTEXT: actual values require executing SQL against the live database"
  > - Do NOT refuse to give SQL
- **Status**: [ ] TODO

## Next Actions (single-variable discipline)
1. **Fix Gap F (prompt only)** → re-run all 8 → confirm Q6 recovers without regressing others.
2. **Fix Gaps B+C+D+E (document only)** → re-ingest → re-run all 8 → confirm all PASS.
3. **Lock v3 baseline** → git commit → proceed to Week 4.

---

# Week 3 QA Test Log — Gap Analysis (v3)

## Test Setup — v3 (current)
- Document: `docs/week3_metadata/metadata_spec_en.md` (unchanged from v2)
- Chunks: 12 (unchanged from v2)
- Retriever: pgvector `<=>` cosine, top_k=4
- LLM: deepseek-chat, temperature=0.0
- **Single variable changed from v2**: Prompt updated (Gap F fix applied in `services/rag_qa.py`)

## Per-Question Results — v3
| # | Question | Verdict | Delta vs v2 | Notes |
|---|---|---|---|---|
| 1 | join emp & bonus | PASS+ | ↑ | LLM self-flagged `ename` non-unique risk (mitigating Gap C via inference — NOT fixed at doc level) |
| 2 | SMITH bonus | PASS | 中性↓ | append-only mention lost this round |
| 3 | avg commission | PASS | 中性↓ | ambiguity flag (Gap E) disappeared — proves auto-flag is unstable |
| 4 | headcount per dept | PASS+ | 持平 | LLM explained ON-clause vs WHERE-clause for PRESIDENT filter |
| 5 | OPERATIONS emps | PASS | 持平 | |
| 6 | dept 20 total comp | **PASS** | ↑↑ **Gap F FIXED** | SQL + `INSUFFICIENT CONTEXT: actual values require executing SQL against the live database` |
| 7 | CEO of dept 50 | PASS+ | ↑ | added "if existed" example SQL, still refused correctly |
| 8 | 总收入（中文） | PARTIAL | 持平 | Gap B still open (doc not touched) |

## Gap Status After v3
| Gap | Status | Note |
|---|---|---|
| A — Q5 retrieval miss (chunk dilution) | FIXED (v2) | Split H2→H3, top_k 3→4, empty-chunk merge |
| B — Total Compensation scope (bonus) | OPEN | Next: append to Rule 2 (v4) |
| C — `ename` uniqueness as join key | OPEN (partially mitigated) | v3 Q1: LLM self-inferred from "One-to-Many" — unreliable, must fix at doc level |
| D — Rule 3 scope (dept vs company-wide) | OPEN | Next: amend Rule 3 (v4) |
| E — "average commission" ambiguity | OPEN (auto-flag unstable) | v2 flagged, v3 didn't — proves must fix at doc level, not rely on LLM |
| F — Over-conservative INSUFFICIENT CONTEXT | **FIXED (v3)** | Prompt clarification worked; no other regressions |

## Next Action
- Second cut: fix Gaps B+C+D+E in `metadata_spec_en.md` (document-only, no prompt change)
- Re-ingest → re-run 8 questions → v4 baseline
- If v4 all PASS: lock baseline, git commit, proceed to Week 4

---

# Week 3 QA Test Log — Gap Analysis (v4)

## Test Setup — v4 (current)
- Document: `docs/week3_metadata/metadata_spec_en.md` (Rule 2, Rule 3, §5 Join Paths updated)
- Chunks: 12
- Retriever: pgvector `<=>` cosine, top_k=4
- LLM: deepseek-chat, temperature=0.0
- **Single variable changed from v3**: Document fixes (Gaps B+C+D+E applied)

## Per-Question Results — v4
| # | Question | Verdict | Delta vs v3 | Evidence |
|---|---|---|---|---|
| 1 | join emp & bonus | PASS++ | ↑ | Explicitly cites §5 `**Constraint**`: "assumed unique", verification SQL, cartesian warning — **Gap C FIXED** |
| 2 | SMITH bonus | PASS | 中性 | Uses "bonus ledger" wording; append-only implied |
| 3 | avg commission | PASS+ | ↑ | "average commission **amount**" — **Gap E FIXED** |
| 4 | headcount per dept | PASS+ | 持平 | Rule 3 + Rule 4, ON clause explained |
| 5 | OPERATIONS emps | PASS | 持平 | |
| 6 | dept 20 total comp | PASS+ | ↑ | "excluding bonus" (Gap B) + "President's deptno is 10" (Gap D) |
| 7 | CEO of dept 50 | PASS+ | 持平+ | Also mentions President deptno=10 |
| 8 | 总收入（中文） | **PASS** | ↑↑ **Gap B FIXED** | Verbatim "**不包含** bonus" + INSUFFICIENT CONTEXT |

## Gap Status After v4 — ALL RESOLVED
| Gap | Status | Version | Evidence |
|---|---|---|---|
| A — Q5 retrieval miss (chunk dilution) | ✅ FIXED | v2 | §4 → H3 split; top_k 3→4 |
| B — Total Compensation scope (bonus) | ✅ FIXED | v4 | Q8 verbatim "不包含 bonus"; Q6 "excluding bonus" |
| C — `ename` uniqueness as join key | ✅ FIXED | v4 | Q1 cites Constraint + verification SQL |
| D — Rule 3 scope (dept vs company-wide) | ✅ FIXED | v4 | Q6, Q7 cite "President's deptno is 10" |
| E — "average commission" ambiguity | ✅ FIXED | v4 | Q3 explicitly "amount" |
| F — Over-conservative INSUFFICIENT CONTEXT | ✅ FIXED | v3 | Q6 restored to "SQL + INSUFFICIENT CONTEXT" |

## Baseline Locked: v4
- ✅ All 8 questions PASS
- ✅ All 6 Gaps resolved
- ✅ Zero regressions from v3
- ✅ Single-variable discipline maintained across all iterations (v1→v2: chunk granularity; v2→v3: prompt; v3→v4: document content)
- **Ready to proceed to Week 4 (DDL injection + permission isolation)**


---

# Week 4 QA Test Log — Gap Analysis (v5)

## Test Setup — v5
- Document: unchanged from v4
- Chunks: 12 (unchanged)
- Retriever: **Hybrid (vector + full-text) with RRF fusion (k=60)**, top_k=4, fetch_multiplier=5
- LLM: deepseek-chat, temperature=0.0
- **Single variable changed from v4**: Retrieval layer only.
  - `ALTER TABLE metadata_docs ADD search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', chunk_content)) STORED`
  - `CREATE INDEX idx_metadata_docs_tsv ON metadata_docs USING GIN (search_tsv)`
  - `services/rag_qa.py`: `retrieve_chunks` rewritten to CTE-based RRF (vector_ranked + keyword_ranked → fused)

## Per-Question Results — v5 (original 8 questions)
| # | Question | Verdict | Delta vs v4 | Notes |
|---|---|---|---|---|
| 1 | join emp & bonus | PASS++ | 持平 | 新出现 "tie-breaker" 建议 |
| 2 | SMITH bonus | PASS | 持平 | |
| 3 | avg commission | PASS+ | 持平 | |
| 4 | headcount per dept | PASS+ | 持平 | |
| 5 | OPERATIONS emps | PASS | 持平 | |
| 6 | dept 20 total comp | PASS+ | 持平 | |
| 7 | CEO of dept 50 | PASS | 微降 | v4 给了 "if existed" 示例 SQL，v5 未给 |
| 8 | 总收入（中文） | PASS | 持平 | chunk preview 与 v4 逐字一致 |

**Result: 8/8 PASS, 0 regressions.**

## Retrieval-layer Diagnostics

### Original 8 questions (debug_hybrid.py on Q1, Q7, Q8)
- **Q1** (English): keyword path hit id=7 (Rule 1); vector path rank-1 also id=7 → RRF 0.0328 (double-hit). Top 4 = v4.
- **Q7** (English, negative query): keyword path **0 hits** — tsquery `'salari' & 'ceo' & 'depart' & '50'` requires all 5 terms; `ceo` and `50` not in any chunk → AND-semantics kills it. Vector path returned 4 candidates (robust to non-existent terms).
- **Q8** (Chinese): keyword path **0 hits** — `websearch_to_tsquery('english', '怎么计算员工的总收入')` treats the whole Chinese sentence as a single token. English dictionary has no Chinese tokenizer.

### Additional 6 exact-token questions (scripts/eval_hybrid.py)
- **0/6 top-4 unchanged** (pure vector vs hybrid RRF top 4 identical).
- **3/6 had keyword hits**, but the hit chunks were **already vector-path rank 1** (id=8 for COALESCE, id=11 for ename constraint) → RRF re-scored them higher but didn't change top-4 membership.
- **4/6 had 0 keyword hits** — AND semantics killed the query due to non-existent tokens (e.g., `say`, `list`, `chunk`, `mention`, `top`, `section` not in any chunk).

## Conclusion — Hybrid retrieval is working; incremental value on 12-chunk corpus is neutral
- **Implementation is correct**: RRF scores match expected math; double-hits elevate score as designed.
- **Value is corpus-size dependent**: at 12 chunks with strong bge-m3 English embeddings, vector top-4 is already clean → hybrid has no room to demonstrate "vector-missed but keyword-rescued" chunks.
- **This is a valid negative result**, not a defect. Hybrid retrieval is retained as infrastructure for future corpus growth (50–100+ chunks), where exact-token scenarios will become common.

## Known Limitations
- **Chinese full-text**: requires tokenizer extension (`zhparser` / `pg_jieba`).
- **AND semantics on natural-language queries**: single non-existent token kills the whole tsquery. Acceptable because vector path handles negative queries robustly (Q7).
- **Stop words**: `DOES NOT` becomes stop words → negative phrases cannot be matched by full-text.

## Next Action
- **Cut 2**: LLM-as-reranker (add `rerank_chunks()` using DeepSeek, re-order the 8-candidate fused list, take top 3–4).
- Note: reranker has a **different optimization axis** than hybrid retrieval (precision on an already-good candidate pool, not recall expansion). Value can appear even if hybrid was neutral.