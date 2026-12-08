"""Rubric loading and scoring.

A rubric has four kinds of criteria:

  must_have     every one must pass, or the opportunity is skipped
  deal_breaker  any one that hits skips the opportunity
  nice_to_have  each pass adds its weight to the score
  risk          any one that hits caps the priority (default: cold)

Missing data: an unanswered must have sends the opportunity to "review".
An unanswered deal breaker is listed as unchecked but does not block.
An unanswered nice to have scores nothing; an unanswered risk is ignored.

Each criterion is either a rule on a field of the opportunity, or a
judgement call answered by hand in the opportunity's "answers" map.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

KINDS = ("must_have", "deal_breaker", "nice_to_have", "risk")
OPERATORS = ("in", "not_in", "equals", "min", "max", "contains_any", "is_true")
PRIORITY_ORDER = {"hot": 0, "warm": 1, "cold": 2, "review": 3, "skip": 4}

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"


class RubricError(ValueError):
    pass


@dataclass
class Criterion:
    id: str
    kind: str
    label: str
    field: str | None = None
    op: str | None = None
    value: Any = None
    weight: float = 1.0

    def evaluate(self, opp: dict) -> str:
        answers = opp.get("answers") or {}
        if self.id in answers:
            return _as_result(answers[self.id])
        if self.field is None:
            return UNKNOWN
        raw = opp.get(self.field)
        if raw is None or raw == "" or raw == []:
            return UNKNOWN
        return PASS if _apply(self.op, raw, self.value) else FAIL


@dataclass
class Rubric:
    name: str
    criteria: list[Criterion]
    hot_min: float = 5
    warm_min: float = 3
    cold_min: float = 1
    risk_cap: str = "cold"

    def of_kind(self, kind: str) -> list[Criterion]:
        return [c for c in self.criteria if c.kind == kind]

    @property
    def max_points(self) -> float:
        return sum(c.weight for c in self.of_kind("nice_to_have"))


@dataclass
class Result:
    name: str
    priority: str
    points: float
    max_points: float
    reasons: list[str] = field(default_factory=list)
    checks: dict[str, str] = field(default_factory=dict)
    gained: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)
    opp: dict = field(default_factory=dict)

    @property
    def score_line(self) -> str:
        pts = _fmt(self.points)
        gained = " ".join(self.gained)
        return f"{pts} of {_fmt(self.max_points)}" + (f": {gained}" if gained else "")


def _fmt(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _as_result(answer: Any) -> str:
    if isinstance(answer, bool):
        return PASS if answer else FAIL
    text = str(answer).strip().lower()
    if text in ("yes", "y", "true", "1", "pass"):
        return PASS
    if text in ("no", "n", "false", "0", "fail"):
        return FAIL
    return UNKNOWN


def _norm(x: Any) -> Any:
    return x.strip().lower() if isinstance(x, str) else x


def _as_list(x: Any) -> list:
    if isinstance(x, list):
        return x
    if isinstance(x, str) and "|" in x:
        return [p.strip() for p in x.split("|") if p.strip()]
    return [x]


def _apply(op: str, raw: Any, value: Any) -> bool:
    if op == "is_true":
        return _as_result(raw) == PASS
    if op in ("min", "max"):
        try:
            num = float(raw)
        except (TypeError, ValueError):
            return False
        return num >= float(value) if op == "min" else num <= float(value)
    if op == "equals":
        return _norm(raw) == _norm(value)
    allowed = {_norm(v) for v in _as_list(value)}
    if op == "in":
        return _norm(raw) in allowed
    if op == "not_in":
        return _norm(raw) not in allowed
    if op == "contains_any":
        return any(_norm(item) in allowed for item in _as_list(raw))
    raise RubricError(f"unknown operator {op!r}")


def load_rubric(path: str | Path) -> Rubric:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    pri = data.get("priority", {})
    criteria: list[Criterion] = []
    seen: set[str] = set()
    for kind in KINDS:
        for entry in data.get(kind, []):
            cid = str(entry.get("id", "")).strip()
            if not cid:
                raise RubricError(f"a {kind} entry has no id")
            if cid in seen:
                raise RubricError(f"duplicate criterion id {cid}")
            seen.add(cid)
            ops = [o for o in OPERATORS if o in entry]
            if len(ops) > 1:
                raise RubricError(f"{cid}: use one operator, found {ops}")
            fld = entry.get("field")
            if fld and not ops:
                raise RubricError(f"{cid}: field {fld!r} needs an operator")
            op = ops[0] if ops else None
            criteria.append(
                Criterion(
                    id=cid,
                    kind=kind,
                    label=entry.get("label", cid),
                    field=fld,
                    op=op,
                    value=entry.get(op) if op else None,
                    weight=float(entry.get("weight", 1)),
                )
            )
    risk_cap = pri.get("risk_cap", "cold")
    if risk_cap not in ("warm", "cold"):
        raise RubricError("priority.risk_cap must be warm or cold")
    return Rubric(
        name=data.get("name", Path(path).stem),
        criteria=criteria,
        hot_min=float(pri.get("hot_min", 5)),
        warm_min=float(pri.get("warm_min", 3)),
        cold_min=float(pri.get("cold_min", 1)),
        risk_cap=risk_cap,
    )


def score(opp: dict, rubric: Rubric) -> Result:
    name = opp.get("name") or opp.get("company") or "(unnamed)"
    res = Result(name=name, priority="skip", points=0, max_points=rubric.max_points, opp=opp)

    for c in rubric.criteria:
        res.checks[c.id] = c.evaluate(opp)

    for c in rubric.of_kind("must_have"):
        r = res.checks[c.id]
        if r == FAIL:
            res.reasons.append(f"fails must have {c.id}: {c.label}")
        elif r == UNKNOWN:
            res.open_questions.append(f"{c.id}: {c.label}")

    for c in rubric.of_kind("deal_breaker"):
        r = res.checks[c.id]
        if r == PASS:
            res.reasons.append(f"deal breaker {c.id}: {c.label}")
        elif r == UNKNOWN:
            res.unchecked.append(f"{c.id}: {c.label}")

    for c in rubric.of_kind("nice_to_have"):
        if res.checks[c.id] == PASS:
            res.points += c.weight
            res.gained.append(c.id)

    for c in rubric.of_kind("risk"):
        if res.checks[c.id] == PASS:
            res.risks.append(f"{c.id}: {c.label}")

    if res.reasons:
        res.priority = "skip"
        res.open_questions, res.unchecked = [], []
        return res

    if res.points >= rubric.hot_min:
        level = "hot"
    elif res.points >= rubric.warm_min:
        level = "warm"
    elif res.points >= rubric.cold_min:
        level = "cold"
    else:
        res.reasons.append("no nice to haves")
        res.priority = "skip"
        res.open_questions, res.unchecked = [], []
        return res

    if res.risks and PRIORITY_ORDER[level] < PRIORITY_ORDER[rubric.risk_cap]:
        level = rubric.risk_cap
        res.reasons.append(f"capped at {level} by risk")

    # Unanswered must haves or deal breakers mean a human has to look.
    if res.open_questions:
        res.reasons.append(f"would be {level} once open questions are answered")
        level = "review"

    res.priority = level
    return res


def score_all(opps: list[dict], rubric: Rubric) -> list[Result]:
    results = [score(o, rubric) for o in opps]
    results.sort(key=lambda r: (PRIORITY_ORDER[r.priority], -r.points, r.name.lower()))
    return results
