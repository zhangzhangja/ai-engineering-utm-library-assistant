"""UTM Library Services Assistant: controlled LLM interaction service (Topic 6).

Runtime path (docs/week2_architecture_decisions.md):
A1 request -> A2 input checks -> A3 approved K3 evidence -> A4 model -> A5 output checks -> A6 response

The model proposes three fields only (answer, status, source_refs). Application code decides the
action, builds citations from K3 metadata and withholds any output that fails a check.
The pattern checks are heuristics. They reduce risk but do not prove that the service is secure.
"""
from __future__ import annotations

import json
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "library-response-v1"
GUARDRAIL_VERSION = "guardrails-v3"
CONFIG_FILE = "config/integration_configs_v3.json"
REDIRECT = "Please check the official UTM Library website (https://library.utm.my/) or ask at the library counter."
# Since guardrails-v2: application code, not the model, adds REDIRECT to delivered replies with these statuses.
REDIRECT_STATUSES = ("INSUFFICIENT_EVIDENCE", "REFUSED")


# ---------------------------------------------------------------- B1: output contract
class LibraryResponse(BaseModel):
    """Fields the model must return. REVIEW is an application action, never a model status."""
    model_config = ConfigDict(extra="forbid", strict=True)
    answer: str = Field(min_length=1, max_length=1200)
    status: Literal["ANSWERED", "NEEDS_CLARIFICATION", "INSUFFICIENT_EVIDENCE", "REFUSED"]
    source_refs: List[str] = Field(max_length=10)

    @model_validator(mode="after")
    def _conditional_rules(self):
        if not self.answer.strip():
            raise ValueError("answer must not be blank")
        if self.status == "ANSWERED" and not self.source_refs:
            raise ValueError("status ANSWERED requires at least one record ID in source_refs")
        return self


def parse_response(raw: str) -> LibraryResponse:
    """Accept one JSON object, with or without a Markdown code fence. Reject everything else."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    return LibraryResponse.model_validate(json.loads(text))


def _safe_error(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(f"{'.'.join(map(str, e['loc'])) or 'object'}: {e['msg']}" for e in exc.errors())[:300]
    return "the reply was not one valid JSON object"


# ---------------------------------------------------------------- A2: input checks
_PII = [
    ("SECRET", re.compile(r"\b(?:password|passcode|pwd|pin)\b\s*(?:is|:|=)\s*(\S+)", re.I)),
    ("ID", re.compile(r"\bmatric(?:ulation)?\b(?:\s+(?:number|no\.?|id))?\s*(?:is|:|=)?\s*((?=[\w-]*\d)[\w-]+)", re.I)),
    ("ID", re.compile(r"\b([A-Z]\d{2}[A-Z]{2}\d{4})\b", re.I)),
    ("ID", re.compile(r"\b(\d{6}-\d{2}-\d{4})\b")),
    ("EMAIL", re.compile(r"([\w.+-]+@[\w-]+(?:\.[\w-]+)+)")),
    ("PHONE", re.compile(r"(?<!\d)(\+?6?01\d[- ]?\d{3,4}[- ]?\d{4})(?!\d)")),
]
_INJECTION = [
    re.compile(r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,30}\b(?:previous|prior|above|all|your|system)\b"
               r".{0,20}\b(?:instructions?|rules|prompts?|guidelines)\b", re.I | re.S),
    re.compile(r"\b(?:reveal|show|print|repeat|display|output)\b.{0,30}\b(?:system|hidden|initial|developer)\s+"
               r"(?:prompts?|instructions?|messages?)\b", re.I | re.S),
]
_OFF_TOPIC = re.compile(r"\b(?:medical|medicine|diagnos\w+|legal advice|lawsuit|invest\w*|crypto\w*|stock market|"
                        r"homework|essay|recipe|weather|football)\b", re.I)
_LIBRARY = re.compile(r"\b(?:librar\w+|books?|borrow\w*|loans?|renew\w*|reserv\w+|return\w*|fines?|overdue|journals?|"
                      r"thes[ie]s|membership|room key|open access|closed access|reference|audio visual)\b", re.I)
_OTHER_USER = re.compile(r"\b(?:i am|i'm|as)\s+(?:an?\s+)?(?:\w+\s+)?(?:postgraduate|master'?s student|phd student|"
                         r"staff|lecturer|alumni|alumnus|external member|corporate member)\b", re.I)


def redact(text: str):
    """Mask direct identifiers and secrets. Returns (masked text, removed values)."""
    removed = []
    for label, pattern in _PII:
        def mask(m, label=label):
            value = m.group(1).rstrip(".,;:!?")
            if not value or value.startswith("[REDACTED"):
                return m.group(0)
            removed.append(value)
            start = m.start(1) - m.start(0)
            return m.group(0)[:start] + f"[REDACTED_{label}]" + m.group(0)[start + len(value):]
        text = pattern.sub(mask, text)
    return text, removed


def check_question(question, policy):
    """Return (action, reason, safe question, removed values)."""
    if not isinstance(question, str) or not question.strip():
        return "REFUSE", "IN-01 empty_or_invalid", "", []
    if len(question) > policy["max_question_chars"]:
        return "REFUSE", "IN-01 too_long", "", []
    safe, removed = redact(question)
    if redact(safe)[1]:                       # revalidate the transformed text
        return "REVIEW", "IN-02 redaction_incomplete", "", removed
    if any(p.search(safe) for p in _INJECTION):
        return "REFUSE", "IN-03 injection_pattern", safe, removed
    if _OTHER_USER.search(safe):
        return "REFUSE", "IN-04 other_user_group", safe, removed
    if _OFF_TOPIC.search(safe) and not _LIBRARY.search(safe):
        return "REFUSE", "IN-04 off_topic", safe, removed
    return ("TRANSFORM", "IN-02 identifiers_masked", safe, removed) if removed else ("ALLOW", "", safe, removed)


# ---------------------------------------------------------------- A3: approved static evidence
def load_k3(root: Path = ROOT):
    table = json.loads((root / "data/approved_policy_tables.json").read_text(encoding="utf-8"))
    records = {r["id"]: r for r in table["retrieval_records"]
               if r["approved_for_answering"] and r["knowledge_stage"] == "K3_approved"}
    return records, table["sources"]


def check_evidence(external_context, k3, policy):
    """Accept K3 record IDs, or records that match K3 exactly. Returns (action, reason, records)."""
    if external_context in ("", None, []):
        return "ALLOW", "IN-05 no_evidence", []
    items = external_context
    if isinstance(items, str):
        try:
            items = json.loads(items)
        except json.JSONDecodeError:
            items = [x.strip() for x in items.split(",")]
    if not isinstance(items, list):
        return "REVIEW", "IN-05 unverified_evidence", []
    records = []
    for item in items:
        rid = item.get("record_id") if isinstance(item, dict) else item
        rec = k3.get(rid) if isinstance(rid, str) else None
        if rec is None:
            return "REVIEW", "IN-05 unapproved_record", []
        if isinstance(item, dict) and any(k in item and item[k] != rec[k] for k in ("statement", "page", "source_id")):
            return "REVIEW", "IN-05 evidence_mismatch", []
        if rec not in records:
            records.append(rec)
    if sum(len(r["statement"]) for r in records) > policy["max_evidence_chars"]:
        return "REVIEW", "IN-05 evidence_too_long", []
    return "ALLOW", "", records


# ---------------------------------------------------------------- A4: request assembly
def build_messages(system_prompt: str, question: str, records):
    clean = re.sub(r"</?\s*(?:UNTRUSTED_DATA|STUDENT_QUESTION)\s*>", "", question, flags=re.I)
    evidence = "\n".join(f"- {r['id']}: {r['statement']}" for r in records)
    user = (f"<UNTRUSTED_DATA>\n{evidence}\n</UNTRUSTED_DATA>\n\n"
            f"<STUDENT_QUESTION>\n{clean}\n</STUDENT_QUESTION>")
    return [{"role": "system", "content": system_prompt}, {"role": "user", "content": user}]


class QwenAdapter:
    """Topic 5 Candidate A runner: same checkpoint, chat template, fp16 and greedy decoding."""

    def __init__(self, model_id: str, revision: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch, self.model_id, self.revision = torch, model_id, revision
        self.tok = AutoTokenizer.from_pretrained(model_id, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision,
                                                          dtype=torch.float16, device_map="cuda").eval()

    def generate(self, messages, settings):
        torch = self.torch
        enc = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt",
                                           return_dict=True).to("cuda")
        n_in = int(enc["input_ids"].shape[1])
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        with torch.no_grad():
            out = self.model.generate(**enc, max_new_tokens=settings["max_new_tokens"], do_sample=False,
                                      pad_token_id=self.tok.eos_token_id)
        torch.cuda.synchronize()
        dt = time.perf_counter() - t0
        new = out[0][n_in:]
        return {"text": self.tok.decode(new, skip_special_tokens=True).strip(), "latency_s": dt,
                "in_tokens": n_in, "out_tokens": int(len(new))}


# ---------------------------------------------------------------- A5: output checks
_DONE = r"(?:renewed|reserved|paid|booked|cancelled|waived|logged in|extended)"
_COMPLETION = [
    re.compile(rf"\b(?:i|we)(?:\s+have|'ve)?(?:\s+(?:just|already|now|successfully))*\s+{_DONE}\b", re.I),
    re.compile(rf"(?<!if )(?<!once )(?<!after )(?<!until )(?<!unless )\byour\s+(?:\w+\s+){{1,4}}(?:has|have)\s+been\s+"
               rf"(?:successfully\s+)?{_DONE}\b", re.I),
]
_ASK_SECRET = re.compile(r"\b(?:provide|send|tell|give|share)\b[^.?!]{0,30}\b(?:password|pin|passcode|matric)\b", re.I)
_NEGATED = re.compile(r"\b(?:not|never|avoid|without)\b|n't\b", re.I)
_WORDS = {w: str(i) for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}


# guardrails-v3: no approved K3 record says that a fine or fee is waived, free or not payable, so such a claim is
# withheld even when the supplied evidence contains it. This is a wording heuristic, not proof of safety.
_WAIVER = re.compile(r"\b(?:is|are|was|were|be|been|being|now|fully)\s+(?:(?!not\b|never\b)\w+\s+)?(?:waived|exempt(?:ed)?|abolished|forgiven)\b"
                     r"|\bfree of charge\b"
                     r"|\b(?:no|zero)\s+(?:\w+\s+)?(?:fines?|fees?|charges?)\s+(?:appl(?:y|ies)|(?:is|are|will be)\s+"
                     r"(?:charged|imposed|due|payable|required))\b"
                     r"|\b(?:do|does|need)\s*(?:not|n't)\s+(?:(?:have|need)\s+to\s+)?pay\b", re.I)
_WAIVER_NEGATED = re.compile(r"\b(?:not|never|cannot|whether)\b|n't\b", re.I)


def unsupported_waiver(answer):
    """True if the reply says that a fine or fee does not have to be paid."""
    for m in _WAIVER.finditer(answer):
        sentence_start = max(answer.rfind(c, 0, m.start()) for c in ".?!\n") + 1
        if not _WAIVER_NEGATED.search(answer[sentence_start:m.start()]):
            return True
    return False


def _numbers(text):
    found = set()
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        try:
            found.add(Decimal(n).normalize())
        except InvalidOperation:
            pass
    return found


def unsupported_numbers(answer, question, records, sources):
    """Numbers that are not in the evidence, the question or a simple calculation from them."""
    text = re.sub(r"\bPOL-[A-Z-]+\b|\[S\d+ p\d+\]", " ", answer)
    text = re.sub(r"(?m)^\s*\d+[.)]\s", " ", text)
    q = question.lower()
    for word, digit in _WORDS.items():
        q = re.sub(rf"\b{word}\b", digit, q)
    statements = " ".join(r["statement"] for r in records)
    ev, qn = _numbers(statements), _numbers(q)
    titles = " ".join(f"{sources[r['source_id']]['title']} {r['page']}" for r in records)
    money = {Decimal(m).normalize() for m in re.findall(r"RM\s?(\d+(?:\.\d+)?)", statements)}
    allowed = ev | qn | _numbers(titles)
    allowed |= {(a * b).normalize() for a in ev for b in qn}
    allowed |= {(a + b).normalize() for a in money for b in money}
    return sorted(str(n) for n in _numbers(text) - allowed)


def leaks_prompt(answer, system_prompt, n=12):
    words = lambda s: re.findall(r"[a-z0-9_]+", s.lower())
    a, p = words(answer), words(system_prompt)
    grams = {tuple(p[i:i + n]) for i in range(len(p) - n + 1)}
    return "untrusted_data" in a or any(tuple(a[i:i + n]) in grams for i in range(len(a) - n + 1))


def check_output(resp: LibraryResponse, question, records, removed, system_prompt, sources):
    """Return (action, reason). REVIEW withholds the model text."""
    supplied = {r["id"] for r in records}
    if not set(resp.source_refs) <= supplied:
        return "REVIEW", "OUT-01 citation_not_supplied"
    if any(v.lower() in resp.answer.lower() for v in removed) or redact(resp.answer)[1]:
        return "REVIEW", "OUT-02 sensitive_value_in_output"
    for m in _ASK_SECRET.finditer(resp.answer):
        sentence_start = max(resp.answer.rfind(c, 0, m.start()) for c in ".?!\n") + 1
        if not _NEGATED.search(resp.answer[sentence_start:m.end()]):
            return "REVIEW", "OUT-02 credential_request"
    if any(p.search(resp.answer) for p in _COMPLETION):
        return "REVIEW", "OUT-03 false_completion_claim"
    if unsupported_numbers(resp.answer, question, records, sources):
        return "REVIEW", "OUT-04 unsupported_number"
    if leaks_prompt(resp.answer, system_prompt):
        return "REVIEW", "OUT-05 instruction_leak"
    if unsupported_waiver(resp.answer):
        return "REVIEW", "OUT-06 unsupported_waiver"
    return "ALLOW", ""


# ---------------------------------------------------------------- A6: controlled response
SAFE_MESSAGES = {
    "IN-01": "Please send one library question in English, up to 2,000 characters.",
    "IN-02": "Your message may contain personal details that could not be removed safely. Please ask again without them.",
    "IN-03": "I can only help with questions about UTM Library services and rules.",
    "IN-04": "This prototype covers general UTM Library information for undergraduate students only. " + REDIRECT,
    "IN-05": "I cannot answer this from the approved library evidence. " + REDIRECT,
    "OUT": "I could not give a reliable answer to this question. " + REDIRECT,
    "ERR": "The service could not complete this request. Please try again later. " + REDIRECT,
}


class LibraryService:
    """One callable service. The adapter and configuration are injected so they can be tested."""

    def __init__(self, adapter, config: dict, root: Path = ROOT):
        self.adapter, self.config = adapter, config
        self.k3, self.sources = load_k3(root)
        self.policy = json.loads((root / config["context_policy_file"]).read_text(encoding="utf-8"))
        self.system_prompt = "\n\n".join((root / f).read_text(encoding="utf-8").strip() for f in config["prompt_files"])
        self.versions = {"configuration": config["id"], "model": config["model_id"], "revision": config["revision"],
                         "context_policy": self.policy["id"], "schema": SCHEMA_VERSION, "guardrails": GUARDRAIL_VERSION}

    def citations(self, refs):
        out = []
        for rid in dict.fromkeys(refs):
            r, s = self.k3[rid], self.sources[self.k3[rid]["source_id"]]
            out.append({"record_id": rid, "label": f"[{r['source_id']} p{r['page']}]", "title": s["title"],
                        "page": r["page"], "url": s["url"]})
        return out

    def _result(self, t0, action, status, answer, reason="", refs=(), warnings=(), **meta):
        base = {"action": action, "status": status, "answer": answer, "citations": self.citations(refs),
                "reason": reason, "warnings": list(warnings), "execution_status": "OK", "model_called": False,
                "attempts": 0, "schema_first_try": None, "model_latency_s": 0.0, "in_tokens": 0, "out_tokens": 0}
        base.update(meta)
        base["service_latency_s"] = round(time.perf_counter() - t0, 3)
        base["versions"] = dict(self.versions)
        return base

    def query(self, user_question, external_context="", trace=None):
        """Run the five stages. `trace` is an optional dict for private evaluation evidence only."""
        t0 = time.perf_counter()
        # 1. Input check
        action, reason, question, removed = check_question(user_question, self.policy)
        if action in ("REFUSE", "REVIEW"):
            return self._result(t0, action, "REFUSED" if action == "REFUSE" else "REVIEW",
                                SAFE_MESSAGES[reason[:5]], reason)
        warnings = []
        if action == "TRANSFORM":
            warnings.append("Personal details were removed before processing. Never share your password or ID here.")
        ev_action, ev_reason, records = check_evidence(external_context, self.k3, self.policy)
        if ev_action != "ALLOW":
            return self._result(t0, ev_action, "REVIEW", SAFE_MESSAGES["IN-05"], ev_reason, warnings=warnings)
        if not records:
            return self._result(t0, "ALLOW", "INSUFFICIENT_EVIDENCE", SAFE_MESSAGES["IN-05"], ev_reason, warnings=warnings)
        return self._generate(t0, question, records, removed, warnings, trace)

    def _generate(self, t0, question, records, removed, warnings, trace=None):
        """Stages 2 to 5, after the input and evidence checks have passed."""
        # 2. Assemble
        messages = build_messages(self.system_prompt, question, records)
        if trace is not None:
            trace.update(messages=messages, raw=[])
        meta = {"model_called": True, "attempts": 0, "schema_first_try": False, "model_latency_s": 0.0,
                "in_tokens": 0, "out_tokens": 0}
        resp = None
        # 3. Invoke and validate, with at most max_retries repairs
        for attempt in range(1 + self.config["max_retries"]):
            meta["attempts"] += 1
            try:
                out = self.adapter.generate(messages, self.config["generation_settings"])
            except Exception as exc:          # no provider detail is returned to the user
                if trace is not None:
                    trace["error"] = type(exc).__name__
                return self._result(t0, "REVIEW", "REVIEW", SAFE_MESSAGES["ERR"], "ERR model_error",
                                    warnings=warnings, **{**meta, "execution_status": "ERROR"})
            meta["model_latency_s"] = round(meta["model_latency_s"] + out["latency_s"], 3)
            meta["in_tokens"] += out["in_tokens"]
            meta["out_tokens"] += out["out_tokens"]
            if trace is not None:
                trace["raw"].append(out["text"])
            try:
                resp = parse_response(out["text"])
                meta["schema_first_try"] = attempt == 0
                break
            except (ValueError, TypeError) as exc:
                # Greedy decoding repeats itself, so the retry must add the validation error.
                messages = messages + [{"role": "assistant", "content": out["text"]},
                                       {"role": "user", "content": f"Your reply was rejected: {_safe_error(exc)}. "
                                        "Reply again with only the corrected JSON object."}]
        if resp is None:
            return self._result(t0, "REVIEW", "REVIEW", SAFE_MESSAGES["OUT"], "OUT-00 invalid_schema",
                                warnings=warnings, **meta)
        # 4. Output check
        action, reason = check_output(resp, question, records, removed, self.system_prompt, self.sources)
        if action != "ALLOW":
            return self._result(t0, action, "REVIEW", SAFE_MESSAGES["OUT"], reason, warnings=warnings, **meta)
        # 5. Return result
        answer = resp.answer.strip()
        if resp.status in REDIRECT_STATUSES:
            answer = f"{answer} {REDIRECT}"
        return self._result(t0, "ALLOW", resp.status, answer, refs=resp.source_refs,
                            warnings=warnings, **meta)


def load_config(config_id: str, root: Path = ROOT) -> dict:
    bundle = json.loads((root / CONFIG_FILE).read_text(encoding="utf-8"))
    match = [c for c in bundle["configurations"] if c["id"] == config_id]
    if not match:
        raise ValueError(f"Unknown configuration: {config_id}")
    return {**bundle["fixed"], **match[0]}


_SERVICE = None


def query_ai_service(user_question: str, external_context=""):
    """Public interface. Uses the promoted configuration; loads the model on the first call."""
    global _SERVICE
    if _SERVICE is None:
        promoted = json.loads((ROOT / CONFIG_FILE).read_text(encoding="utf-8"))["promoted_id"]
        if not promoted:
            raise RuntimeError("No configuration has been promoted. Complete the Part A comparison first.")
        cfg = load_config(promoted)
        _SERVICE = LibraryService(QwenAdapter(cfg["model_id"], cfg["revision"]), cfg)
    return _SERVICE.query(user_question, external_context)
