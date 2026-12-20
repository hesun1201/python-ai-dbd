### Week 3 — English AI-Ready Metadata Spec + RAG Gap Analysis

**Artifact**: `docs/week3_metadata/`

- **`metadata_spec_en.md`** — Authoritative English spec for the HR domain (emp/dept/bonus),
  written explicitly for LLM consumption: table semantics, enum values, 4 critical business
  rules (Rules 1–4), join paths with uniqueness constraint, DDL appendix.
- **`qa_test_log.md`** — Red-team evaluation log tracking **6 context gaps** discovered and
  closed across 4 iterations (`v1 → v4`):

  | Gap | Symptom | Root Cause | Fix | Fixed in |
  |---|---|---|---|---|
  | A | Q5 missed Rule 4 | Chunk dilution (4 rules in 1 chunk) | Split §4 → H3 subsections; top_k 3→4 | v2 |
  | B | Q8 didn't mention bonus scope | `2.3 bonus` chunk not retrieved | Append Total Comp definition to Rule 2 | v4 |
  | C | `ename` uniqueness unstated | Doc-level omission | Append Constraint to §5 Join Paths | v4 |
  | D | Rule 3 scope ambiguous | Doc-level omission | Amend Rule 3 with scope clarification | v4 |
  | E | "average commission" ambiguous | Doc-level omission | Append Disambiguation to Rule 2 | v4 |
  | F | Q6 refused to give SQL | Prompt over-triggered INSUFFICIENT CONTEXT | Prompt clarification | v3 |

- **Final result**: 8/8 evaluation questions PASS, 6/6 Gaps resolved.
- **Methodology**: Single-variable discipline — each iteration changed exactly one layer
  (chunk granularity → prompt → document content), giving clean attribution of improvements.