"""Command line entry point: fitscore RUBRIC OPPORTUNITIES [options]."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from .core import Result, RubricError, load_rubric, score_all


def load_opportunities(path: str) -> list[dict]:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        return data if isinstance(data, list) else data.get("opportunities", [])
    if p.suffix.lower() == ".csv":
        rows = []
        for row in csv.DictReader(io.StringIO(text)):
            opp: dict = {}
            answers: dict = {}
            for key, val in row.items():
                if key is None:
                    continue
                val = (val or "").strip()
                if key.startswith("answer."):
                    if val:
                        answers[key.split(".", 1)[1]] = val
                else:
                    opp[key] = val
            if answers:
                opp["answers"] = answers
            rows.append(opp)
        return rows
    raise SystemExit(f"unsupported file type {p.suffix}: use .json or .csv")


def render_text(results: list[Result], explain: bool) -> str:
    width = max([len(r.name) for r in results] + [12])
    lines = [f"{'PRIORITY':<9} {'OPPORTUNITY':<{width}}  SCORE"]
    for r in results:
        lines.append(f"{r.priority.upper():<9} {r.name:<{width}}  {r.score_line}")
        if explain:
            for why in r.reasons:
                lines.append(f"{'':<9} {'':<{width}}  . {why}")
            for risk in r.risks:
                lines.append(f"{'':<9} {'':<{width}}  ! risk {risk}")
            for q in r.open_questions:
                lines.append(f"{'':<9} {'':<{width}}  ? open {q}")
            for q in r.unchecked:
                lines.append(f"{'':<9} {'':<{width}}  ~ unchecked {q}")
    return "\n".join(lines)


def render_markdown(results: list[Result], rubric_name: str) -> str:
    out = [f"# Fit report: {rubric_name}", "",
           "| Priority | Opportunity | Score | Risks | Notes |",
           "|---|---|---|---|---|"]
    for r in results:
        risks = "; ".join(r.risks) or ""
        notes = "; ".join(
            r.reasons
            + [f"open {q}" for q in r.open_questions]
            + [f"unchecked {q}" for q in r.unchecked]
        )
        out.append(f"| {r.priority} | {r.name} | {r.score_line} | {risks} | {notes} |")
    return "\n".join(out)


def render_json(results: list[Result]) -> str:
    return json.dumps(
        [
            {
                "name": r.name,
                "priority": r.priority,
                "points": r.points,
                "max_points": r.max_points,
                "score": r.score_line,
                "checks": r.checks,
                "risks": r.risks,
                "reasons": r.reasons,
                "open_questions": r.open_questions,
                "unchecked": r.unchecked,
            }
            for r in results
        ],
        indent=2,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="fitscore",
        description="Score opportunities against must haves, nice to haves, deal breakers and risks.",
    )
    ap.add_argument("rubric", help="rubric file (.toml)")
    ap.add_argument("opportunities", help="opportunities file (.json or .csv)")
    ap.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")
    ap.add_argument("-e", "--explain", action="store_true", help="show why each result landed where it did")
    ap.add_argument("--hide-skipped", action="store_true", help="leave skipped opportunities out")
    args = ap.parse_args(argv)

    try:
        rubric = load_rubric(args.rubric)
    except RubricError as err:
        print(f"rubric error: {err}", file=sys.stderr)
        return 2

    results = score_all(load_opportunities(args.opportunities), rubric)
    if args.hide_skipped:
        results = [r for r in results if r.priority != "skip"]

    if args.format == "json":
        print(render_json(results))
    elif args.format == "markdown":
        print(render_markdown(results, rubric.name))
    else:
        print(render_text(results, args.explain))
    return 0


if __name__ == "__main__":
    sys.exit(main())
