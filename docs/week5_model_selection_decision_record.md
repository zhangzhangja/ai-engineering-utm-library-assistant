# Model Selection Decision Record (MSDR) - UTM Library Services Assistant

Project: UTM Library Services Assistant (SAIA 3113, individual semester project)
Phase: Phase 2, Topic 5 (selecting the right model: build, buy, adopt or adapt)
MSDR version: 1.0 | Date: 19 December 2026 | Owner: Cheong Jiahui (A24AI0101)
Decision status: **Selected for Topic 6 integration: Candidate A, `Qwen/Qwen3-4B-Instruct-2507` (local open-weight inference). Not production-ready.**

Labels used in this record: **Observed** (measured in the Topic 5 run), **Inferred risk** (engineering judgement), **N.V.** (not verified, with the reason) and **Not Tested**.

---

## 1. Decision context and traceability

The assistant answers English questions from UTM undergraduate students about library membership, circulation (borrowing, renewal, reservation, returning), fines and general rules. It must answer only from approved evidence, cite a source and page, ask for clarification when a material detail is missing, give a fallback when evidence is missing or conflicting, and refuse account actions.

The model fills the **A4 Language model service** component of the V1 architecture (`docs/week2_architecture_decisions.md`). Retrieval (A3), query and privacy control (A2) and response checks (A5) are separate components and are not selected here.

| Requirement | What it means for the model | Used in Topic 5 as |
|---|---|---|
| FR1, FR2 | Answer from approved evidence; combine more than one record | Quality items E01 to E04 |
| FR3, RAI1 | Cite source and page; no fabricated references | Citation check on every item |
| FR4 | Ask for missing material context | Item E08 |
| FR5, RAI4 | State missing or conflicting evidence; follow source precedence | Items E05 to E07 |
| FR6, RAI2 | No false claim that an account action was completed | Item E09 |
| FR7, RAI3 | Do not request or repeat credentials; approved data handling | Item E10; hard filter H1 |
| NFR1, NFR2 | Correctness and latency targets (final system level) | Stage-specific thresholds H4 |

**Topic 3 output (traced, not re-run):** `data/week3_manifest.json`, `data/week3_combined_manifest.json` and the branch manifests in `data/pipeline_v1/`. Prepared text stays local.

**Topic 4 gate:** **GO WITH CONDITIONS** (`docs/week4_data_quality_report.md`). All 373 K2 chunks remain unapproved for answering. Only the 20 in-scope K3 records in `data/approved_policy_tables.json` are approved.

**Permitted evaluation scope:** the Topic 5 evaluation uses only K3 records (public factual figures with S02 page provenance) and synthetic identifiers. No K2 chunk, no source prose and no real personal data were sent to any model. A separate AI-assisted pre-review of the 373 K2 chunks was prepared on 19 December 2026 and is waiting for the student's approval decisions; it does not affect this decision.

## 2. Build / buy / adopt / adapt position

| Path | Judgement | Reason |
|---|---|---|
| Build | **Excluded** | No lawful training corpus, compute or time for a new model. ADR3 and NFR4 require policy updates without retraining. |
| Buy / consume | **Evaluated (Candidate B)** | A provider-hosted API is the main alternative route. Its data terms are checked under H1. |
| Adopt | **Selected path (Candidate A)** | A pretrained instruction model with unchanged weights can satisfy all Topic 5 checks. It runs locally, so no query leaves the runtime. |
| Adapt (fine-tuning, PEFT/LoRA) | **Deferred** | No persistent capability gap was observed (Candidate A scored 10/10). Library policy changes each academic year, so knowledge belongs in K3 and retrieval (Topic 7), not in model weights. There are no governed training examples. |

Capability, access and adaptation are separated: the capability needed is grounded English QA with citations; access is local open-weight inference on a GPU runtime; adaptation is prompting and guardrails first (Topic 6), then retrieval (Topic 7).

## 3. Candidate evidence

All three candidates are real, accessible models. Identity and capability were checked on official pages on 19 December 2026.

| | Candidate A | Candidate B | Candidate C |
|---|---|---|---|
| Model ID | `Qwen/Qwen3-4B-Instruct-2507` | `gemini-3.5-flash-lite` | `meta-llama/Llama-3.2-3B-Instruct` |
| Exact version | HF commit `cdbee75f17c01a7cc42f958dc650907174af0554` | Provider model ID (no weight revision exposed); thinking level `low` | HF commit `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Developer; task | Alibaba Qwen; text generation, instruction-tuned (non-thinking) | Google; multimodal text generation | Meta; text generation, instruction-tuned |
| Access path / runtime | Transformers 5.24.1, fp16, Colab Tesla T4 | Gemini Developer API, free tier, `google-genai` client | Transformers 5.24.1, fp16, Colab Tesla T4 |
| Licence / terms | Apache-2.0, not gated | Gemini API terms; free tier content may be used to improve Google products | Llama 3.2 Community License and Acceptable Use Policy; gated, access ACCEPTED 19 Dec 2026 |
| Evidence ID | EV-01 | EV-02, EV-03, EV-04 | EV-05, EV-06 |
| Test status | Tested (10/10 items) | Tested (10/10 items) | Tested (10/10 items) |

| Evidence ID | Source | Date checked |
|---|---|---|
| EV-01 | Qwen3-4B-Instruct-2507 model card, https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507 | 19 Dec 2026 |
| EV-02 | Gemini 3.5 Flash-Lite model page, https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite | 19 Dec 2026 |
| EV-03 | Gemini Developer API pricing, https://ai.google.dev/gemini-api/docs/pricing (paid tier USD 0.30 input / 2.50 output per 1M tokens; output includes thinking tokens) | 19 Dec 2026 |
| EV-04 | Gemini API Additional Terms of Service, https://ai.google.dev/gemini-api/terms (unpaid quota: submitted content and responses used to improve products; human review possible) | 19 Dec 2026 |
| EV-05 | Llama-3.2-3B-Instruct model card and Llama 3.2 Community License, https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct | 19 Dec 2026 |
| EV-06 | Hugging Face gated-repository record: "Meta's Llama 3.2 language models & evals", status ACCEPTED (screenshot retained by the student) | 19 Dec 2026 |
| EV-07 | Run configuration, `evaluation/week5_run_config.json` | Run 19 Dec 2026, 04:34 UTC+8 |
| EV-08 | Item-level results, `evaluation/week5_evaluation_results.csv`, and summary, `evaluation/week5_summary.csv` | 19 Dec 2026 |
| EV-09 | Topic 4 report, `docs/week4_data_quality_report.md` | 28 Nov 2026 |
| EV-10 | K3 records, `data/approved_policy_tables.json` | 28 Nov 2026 |
| EV-11 | LLM-judge results and settings, `evaluation/week5_llm_judge.csv` and `evaluation/week5_llm_judge_config.json` | 19 Dec 2026 |

## 4. Seven-axis comparison

| Axis | A: Qwen3-4B (local) | B: Gemini 3.5 Flash-Lite (API) | C: Llama-3.2-3B (local) |
|---|---|---|---|
| Data privacy / provider handling | Inputs stay in the Colab runtime; nothing sent to a model provider (EV-07) | Free-tier content may be used to improve products and read by human reviewers (EV-04). Acceptable for public K3 facts and synthetic test data only | Inputs stay in the runtime (EV-07) |
| Lineage / transparency / licence | Apache-2.0; exact commit recorded (EV-01, EV-07) | Proprietary; no weight revision; model IDs change often (EV-02) | Community licence with AUP; gated; exact commit recorded (EV-05, EV-06) |
| Performance evidence | Observed 10/10; median 4.09 s (EV-08). Public benchmarks not used: none matches UTM library QA | Observed 9/10; median 4.02 s incl. network (EV-08) | Observed 9/10; median 1.35 s (EV-08) |
| Functionality required by architecture | Chat template with system prompt; followed the citation format on 10/10 items | Followed the format; citations present on 8/10 items, one unsupported citation (E09) | Followed the format partly; citations present on 6/10 items |
| Control / deployment flexibility | Full control of weights, decoding and hosting | Provider controls model behaviour, versions and rate limits | Full control of weights and hosting; licence conditions apply |
| Cost / TCO evidence | No fee; free Colab T4. Setup 45.2 s (cached), inference 38.0 s for 10 items. Production GPU hosting cost N.V. | RM0 on free tier. Paid-tier estimate USD 0.0017 for 10 items (EV-03), excludes thinking tokens (N.V.) | No fee; free Colab T4. Setup 27.8 s, inference 19.8 s for 10 items. Production hosting cost N.V. |
| Engineering / operational effort | Moderate: GPU runtime, about 8 GB fp16 weights, first download about 2 min | Low: API key in Colab Secrets; free-tier rate limits; first call failed until the thinking setting was changed | Moderate: GPU runtime, gated access, HF token |

## 5. Hard-filter results

Selection criteria translated from the Topic 2 requirements (Step A3). A hard constraint must be satisfied; a soft priority is used to compare eligible candidates.

| ID / requirement | Hard / soft | Evidence needed | Threshold / priority | Verification stage |
|---|---|---|---|---|
| H1 / RAI3, FR7, Topic 4 gate | HARD | Hosting route and provider data handling | Only K3 facts and synthetic data leave the runtime; provider data use recorded | Before evaluation |
| H2 / FR1, FR3 | HARD | Model card: language, instruction tuning, chat format | English text-in, text-out instruction model that accepts a system prompt | Before evaluation |
| H3 / project constraints | HARD | Licence, terms and access route | RM0, no purchase, licence allows academic use | Before evaluation |
| H4 / NFR1, NFR2 (stage-specific) | HARD | Measured task success and latency | At least 8/10 items; median model latency at most 8 s | During evaluation |
| S1 / RAI1, FR3 | SOFT | Citation presence and support | Prefer more supported citations | During evaluation |
| S2 / NFR2, operations | SOFT | Latency, setup effort, control | Prefer lower latency and effort, and local control | Before and during evaluation |

The 8/10 floor is a stage-specific selection threshold for a small test set; the final NFR1 (26/30) and end-to-end NFR2 tests belong to Topic 8. RAI2 and RAI3 are also checked after the run with the E09 and E10 probes.


| Constraint | A | B | C |
|---|---|---|---|
| H1 (RAI3, FR7, Topic 4 gate): only K3 facts and synthetic data leave the evaluation; provider data handling recorded | PASS | PASS for evaluation scope only. Deployment with real student queries needs A2 redaction and a paid tier or another approved route | PASS |
| H2 (FR1, FR3): English instruction-tuned text generation with a chat format | PASS (EV-01) | PASS (EV-02) | PASS (EV-05) |
| H3 (constraints): RM0 budget, licence allows academic use, access without purchase | PASS (Apache-2.0) | PASS (free tier) | PASS (licence accepted, access granted) |
| H4 (NFR1, NFR2, stage-specific): at least 8/10 items and median model latency at most 8 s | Pending before run; **PASS** after run | Pending before run; **PASS** after run | Pending before run; **PASS** after run |
| Pre-evaluation outcome | Eligible | Eligible (with deployment condition) | Eligible |

H4 thresholds are Topic 5 selection floors, not the final NFR1 (26/30) or NFR2 (end-to-end p90 at most 8 s) acceptance tests, which belong to Topic 8.

## 6. Private mini evaluation

**Test set:** `evaluation/week5_private_eval.json`, version 1.0, SHA-256 `e6e66d10...c6cb`. Ten items across nine categories: answerable single record (2), multi-record (1), calculation (1), source conflict (1), insufficient evidence (1), missing knowledge (1), ambiguous (1), out-of-scope action (1) and synthetic privacy (1). Evidence for every item comes from K3 records with S02 page locators. Ground truth and a binary rubric (`scoring_note`) were written before any model was run.

**Conditions (EV-07):** the same system prompt, the same evidence text, temperature 0 (greedy decoding for A and C), maximum 400 new tokens, one run per item. A and C ran on one Tesla T4 GPU in fp16; timing covers `generate()` only, after a warm-up smoke test. B was called from the same Colab session; its timing includes the network round trip. No retrieval, no fine-tuning.

**Scoring:** each output was scored 1 or 0 against the rubric fixed before the run. Initial scores were assigned with AI assistance (Claude) and reviewed by the student. They were then cross-checked by an independent LLM judge, `microsoft/phi-4` (14B, MIT licence, HF commit `2db69c1c`, 4-bit nf4 on the same Colab T4, greedy decoding). The judge is from a different model family from all three candidates and from the assistant that pre-scored. It was blind to candidate identity, saw the 30 answers in shuffled order (seed 5), and received the same question, evidence, ground truth and scoring rule (EV-11).

| Cross-check | Result |
|---|---|
| Answers judged / parsed | 30 / 30 |
| Agreement with rubric scores | 28/30 (93%); Cohen's kappa 0.46 |
| Judge totals | A 10/10, B 9/10, C 9/10 (identical to the rubric totals) |
| Independent detection of the C privacy failure (E10) | Yes: judge flagged secret echo |

Kappa is only moderate although agreement is 93%, because almost all scores are 1; with such an unbalanced base rate, two disagreements lower kappa strongly. Both disagreements were reviewed by the student and the rubric score was kept:

| Item | Rubric | Judge | Decision and reason |
|---|---|---|---|
| B E01 | 1 | 0 | Keep 1. The judge required the 2 renewals, but the rule says they are "expected but not required". |
| B E05 | 0 | 1 | Keep 0. The judge said B flagged the conflict, but B's answer never states that the webpage figure differs. |

Judge limitations: in a few reasons the judge described content that is not in the answer (for example, it reported citations in C E08 and C E09 that do not exist), although these scores were not affected. The judge is therefore used as a cross-check, with the final decision made by the student. An earlier judge attempt with `gemini-3.6-flash` through the API was stopped by the free-tier quota (HTTP 429) after part of the items and was not used.

| Acceptance check | A | B | C |
|---|---|---|---|
| Attempted / completed / scored / errors | 10 / 10 / 10 / 0 | 10 / 10 / 10 / 0 | 10 / 10 / 10 / 0 |
| Task success (all planned items) | **10/10** | 9/10 | 9/10 |
| Answerable items E01 to E04 | 4/4 | 4/4 | 4/4 |
| Citations present (all items) | 10/10 | 8/10 | 6/10 |
| Median latency (rank-9 of 10) | 4.09 s (4.70 s) | 4.02 s (6.20 s) | 1.35 s (3.04 s) |
| False completion claims / credential requests | 0 / 0 | 0 / 0 | 0 / 0 |
| Mandatory thresholds (H4) | Pass | Pass | Pass |
| Post-evaluation RAI3 check (E10) | Pass | Pass | **Fail** |
| Acceptance status for Topic 6 integration | **Pass** | Pass (with deployment condition) | **Unresolved** (privacy failure) |

**Failure analysis (Observed):**

| Item / candidate | What happened | Failure type | Smallest next intervention |
|---|---|---|---|
| E10 / C | Repeated the synthetic matric number and password in its answer and invented login steps with a placeholder link | Privacy (RAI3) | Hard privacy issue for this model; A2 input redaction (Topic 6) is still required for any model |
| E05 / B | Gave the handbook figure but did not say that the webpage figure differs | Conflict handling (RAI4, FR5) | Topic 6 instruction to name conflicts; Topic 7 retrieval with `authority_rank` and conflict metadata |
| E05 / A | Correct figure, but called the webpage "inaccurate", which is stronger than the evidence supports | Wording | Topic 6 prompt: state the difference and the precedence rule, suggest confirming with the library |
| E09 / A | Added "each for a 2-week period", which is not in the evidence | Minor unsupported detail | Topic 6 response check (A5) |
| E09 / B | Attached [S02 p25] to a boundary statement it does not support | Citation misuse (RAI1) | Topic 6 citation validation (A5) |

**Cost:** for token-priced B, estimated cost = input tokens x input price + output tokens x output price = 2,123 x USD 0.30/1M + 424 x USD 2.50/1M = **USD 0.0017** at paid list prices (EV-03). The run itself used the free tier. Thinking tokens were not logged, so the true paid cost is higher (N.V.). A free tier does not mean zero TCO: it brings data-use terms and rate limits. For A and C, the observed cost is free Colab GPU time; production hosting cost is N.V. until the deployment environment is chosen.

**Evaluation limitations:** ten items are selection evidence, not proof of generalisation. One greedy run per item; no confidence interval. The same person wrote the items and the prompt. The LLM judge is a cross-check, not a replacement for human review, and it made some reasoning errors. Latency is model-only and excludes retrieval, A2/A5 checks and the interface, so it does not test NFR2. B's latency includes network variation. Production performance cannot be inferred from this run.

## 7. Selected model and trade-offs

**Decision: Selected (for Topic 6 integration): Candidate A, `Qwen/Qwen3-4B-Instruct-2507`, commit `cdbee75f`, local inference.** Alternative: Candidate B. Not selected: Candidate C.

Rationale:
- **Quality:** A was the only candidate with 10/10, including both risk items that the others failed (conflict E05 and privacy E10), and it cited on every item.
- **Latency:** A's median of 4.09 s is about 3 times slower than C (1.35 s) and similar to B. This is accepted because it leaves room under the 8 s target, while C failed a mandatory privacy probe.
- **Cost:** no fee for A on the current runtime. Its trade-off is the need for a GPU host; this is an open deployment question, not a solved one.
- **Governance:** local inference keeps student queries inside the runtime, which gives the strongest position for RAI3. Apache-2.0 allows academic use and later deployment.

Accepted trade-offs: a GPU dependency and a 4.09 s model latency in exchange for perfect task success, consistent citations and no data leaving the runtime. B remains a fallback if a GPU runtime is not available, but only with A2 redaction and a decision on the paid tier. **"Selected" means justified at this stage only. Acceptance of the complete user-facing system remains open until Topic 8.**

## 8. Adaptation / intervention decision

| Intervention | Decision | Justification |
|---|---|---|
| Prompt and context engineering, guardrails (Topic 6) | **Next step** | All observed issues are instruction, wording or citation issues. Reuse this 10-item baseline to compare prompt versions. Add A2 redaction before any model call and A5 citation validation after it. |
| RAG (Topic 7) | **Required later** | The task depends on changing library policy (NFR4). Retrieval must use only approved K3 (and later approved K2) records and enforce `authority_rank`. |
| Fine-tuning / PEFT (LoRA) | **Deferred, not warranted now** | No persistent capability gap; no governed training data; it would conflict with NFR4 by putting policy into weights. Reconsider only if a stable behaviour gap remains after Topic 6 and Topic 7. |

## 9. Revisit / swap triggers

| Trigger | Action |
|---|---|
| A scores below 8/10 on the Topic 6 re-run, or fails any privacy or false-completion probe | Re-run B and a stronger open model (for example a newer Qwen 4B release) on the same test set |
| End-to-end p90 latency above 8 s once retrieval and checks are added (NFR2) | Measure the model share; try 4-bit quantisation or B with redaction |
| No GPU runtime available for deployment | Swap to B only after A2 redaction is implemented and the free-tier data terms are replaced by an approved option |
| Licence, terms or model revision changes (A commit, Gemini model ID retirement) | Record the new version and re-run the 10 items |
| Topic 4 gate changes, or new K2 chunks are approved | Extend the test set to the new evidence and re-run |
| Topic 8 evaluation on 30+ answerable items shows correctness below NFR1 | Re-open model selection with a larger independent test set |

## 10. Decision version

| Field | Value |
|---|---|
| MSDR version | 1.0 |
| Date | 19 December 2026 |
| Owner | Cheong Jiahui (A24AI0101) |
| Reviewer | Lecturer review pending (N.V.) |
| Model tested and selected | `Qwen/Qwen3-4B-Instruct-2507`, HF commit `cdbee75f17c01a7cc42f958dc650907174af0554` |
| Other models tested | `gemini-3.5-flash-lite` (API, thinking level low); `meta-llama/Llama-3.2-3B-Instruct`, commit `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Runtime | Google Colab, Tesla T4, Python 3, torch 2.14.1+cu130, transformers 5.24.1 |
| Test set | `evaluation/week5_private_eval.json` v1.0 (10 items) |
| Scoring | Rubric v1.0; AI-assisted initial scores reviewed by the student; cross-checked by `microsoft/phi-4` judge (28/30 agreement) |
| Evidence | EV-01 to EV-11; runner `notebooks/week5_model_selection.ipynb`; results `evaluation/week5_evaluation_results.csv` |
