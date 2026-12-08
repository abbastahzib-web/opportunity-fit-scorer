<img src="assets/header.svg" alt="Opportunity Fit Scorer" width="100%">

A small tool for deciding where to spend your time. You write down what an
opportunity must have, what would make it better, what rules it out and what
should make you cautious. The scorer applies those rules the same way to every
role, deal or engagement in your pipeline and sorts them into hot, warm, cold,
review or skip.

I built the first version of this rubric to triage senior commercial roles and
fractional GTM work. Writing the criteria down did more than the scoring: it
forced me to say out loud which things were real requirements and which were
preferences. Most people, and most early stage sales teams, skip that step and
chase everything.

## Why a rubric and not a gut call

* Everything looks interesting when the pipeline is thin. A written rubric stops
  you saying yes to the wrong things for the wrong reasons.
* Must haves and nice to haves are different kinds of criteria. Mixing them into
  one weighted score lets a strong "nice" hide a missing "must".
* Deal breakers should end the conversation, not lower a score.
* Risks are not deal breakers. They are things you can live with, but they should
  stop anything from looking like a top priority.
* Missing information is its own state. If you do not know whether a must have is
  met, the answer is "go and find out", not "probably fine".

The same logic works for an ICP: swap "opportunity" for "account" and you have a
qualification rubric a founder and a first sales hire can agree on.

## How scoring works

```mermaid
flowchart TD
    A["Opportunity<br/>role, deal or engagement"] --> B{"Any deal breaker hit?"}
    B -- yes --> S["SKIP"]
    B -- no --> C{"Every must have met?"}
    C -- "one fails" --> S
    C -- "all met or unknown" --> D["Score nice to haves<br/>add the weight of each one met"]
    D --> E{"Points scored"}
    E -- "below cold_min" --> S
    E -- "cold_min up to warm_min" --> CO["COLD"]
    E -- "warm_min up to hot_min" --> W["WARM"]
    E -- "hot_min or more" --> H["HOT"]
    H --> F{"Any risk hit?"}
    W --> F
    CO --> F
    F -- "yes: cap at cold" --> G{"Any must have unanswered?"}
    F -- no --> G
    G -- yes --> R["REVIEW<br/>find out, then score again"]
    G -- no --> OUT["Final priority"]

    classDef step fill:#1F4E79,stroke:#1F4E79,color:#ffffff
    classDef gate fill:#ffffff,stroke:#1F4E79,color:#1F4E79
    classDef hot fill:#cf222e,stroke:#a40e26,color:#ffffff
    classDef warm fill:#bf8700,stroke:#9a6700,color:#ffffff
    classDef cold fill:#0969da,stroke:#0550ae,color:#ffffff
    classDef review fill:#8250df,stroke:#6639ba,color:#ffffff
    classDef skip fill:#6e7781,stroke:#57606a,color:#ffffff
    class A,D,OUT step
    class B,C,E,F,G gate
    class H hot
    class W warm
    class CO cold
    class R review
    class S skip
```

| Criterion | Effect |
|---|---|
| Must have | Every one must pass. One fail means skip. One unanswered means review. |
| Deal breaker | Any hit means skip. Unanswered ones are listed as unchecked. |
| Nice to have | Each pass adds its weight (default 1) to the score. |
| Risk | Any hit caps the priority, by default at cold. |

Priority comes from the points scored on nice to haves, against thresholds you
set in the rubric (`hot_min`, `warm_min`, `cold_min`). Zero points means skip:
if nothing about an opportunity is attractive beyond the basics, it is not worth
the time.

## Quick start

Needs Python 3.11 or newer. No other dependencies.

```bash
git clone https://github.com/abbastahzib-web/opportunity-fit-scorer
cd opportunity-fit-scorer
python -m fitscore rubrics/commercial-leadership-role.toml examples/roles.json --explain
```

Output on the sample data (all companies are made up):

```
PRIORITY  OPPORTUNITY                               SCORE
HOT       Kestrel Grid: VP Sales Europe             6.5 of 7.5: N1 N2 N3 N4 N5 N7
                                                    ~ unchecked D3: Personal cash investment required
COLD      Lumen Qubit Labs: Head of Partnerships    4 of 7.5: N1 N2 N3 N4
                                                    . capped at cold by risk
                                                    ! risk R2: Individual contributor seat with no team
                                                    ~ unchecked D3: Personal cash investment required
COLD      Harbor Ledger: Chief Revenue Officer      3 of 7.5: N1 N4 N7
                                                    . capped at cold by risk
                                                    ! risk R1: Private equity owned
                                                    ~ unchecked D3: Personal cash investment required
REVIEW    Tidewater AI: GM Benelux                  5.5 of 7.5: N1 N2 N3 N5 N7
                                                    . would be hot once open questions are answered
                                                    ? open M5: Posting is live and recent (30 days or less)
                                                    ~ unchecked D3: Personal cash investment required
SKIP      Fennic Robotics: VP Growth                5.5 of 7.5: N1 N2 N3 N5 N7
                                                    . deal breaker D2: Core of the role is a motion you do not want to own
SKIP      Ostrava Data Co: Account Executive        1 of 7.5: N1
                                                    . fails must have M2: Leadership or senior individual seat, not junior
SKIP      Pallas Compute: Director Strategic Sales  0 of 7.5
                                                    . fails must have M5: Posting is live and recent (30 days or less)
                                                    . deal breaker D1: Fluent language outside your set required
```

Other formats: `-f markdown` for a table you can paste into a doc or a ticket,
`-f json` to feed another tool. `--hide-skipped` drops the skips.

To install it as a command:

```bash
pip install .
fitscore rubrics/fractional-gtm-engagement.toml examples/engagements.csv
```

## Writing a rubric

Rubrics are TOML files. Each criterion has an `id`, a `label`, and either a rule
on a field or no field at all (a judgement call you answer by hand).

```toml
[[must_have]]
id = "M3"
label = "Sells to businesses"
field = "customer"
in = ["enterprise", "mid market", "b2b"]

[[nice_to_have]]
id = "N5"
label = "Warm route in"
field = "route"
equals = "warm"
weight = 1.5

[[nice_to_have]]
id = "N6"
label = "Existing relationships in the customer base"
# no field: answer it per opportunity
```

Operators: `in`, `not_in`, `equals`, `min`, `max`, `contains_any` (for list
fields), `is_true`. Text matching ignores case.

Two rubrics ship as starting points:

* `rubrics/commercial-leadership-role.toml` for screening senior sales, GTM and
  partnership roles at B2B tech companies.
* `rubrics/fractional-gtm-engagement.toml` for deciding whether a portfolio
  company is a good fit for a short GTM or ICP engagement.

Every value in them is an example. Change them to match your own criteria.

## Opportunity files

JSON (a list of objects) or CSV. Fields are whatever your rubric refers to.
Answers to judgement calls go in an `answers` map in JSON, or in columns named
`answer.<id>` in CSV. In CSV, separate list values with `|`.

```json
{
  "name": "Kestrel Grid: VP Sales Europe",
  "function": "sales",
  "stage": "Series A",
  "mandate": ["multi market", "channel"],
  "route": "warm",
  "answers": {"N6": "no"}
}
```

An answer always wins over a field rule, so you can override the rubric for one
opportunity when you know better.

## Tests

```bash
python -m unittest discover -s tests
```

## License

MIT
