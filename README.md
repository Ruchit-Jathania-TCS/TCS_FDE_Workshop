# Data pack

All companies, people and numbers are synthetic.

| Path | What it is |
|---|---|
| `BUSINESS-BRIEF.md` | **Start here.** The client, their pain points, what to build |
| `RULES.md` | How a case must be decided. Read second |
| `master-data/` | CMDB records, discovery scan, documented and observed dependencies, changes, users |
| `practice-cases/` | 10 cases, each a folder with `case.json` |
| `expected-results-practice.json` | Right answers for the practice cases (ignore the `clean` and `unsafe_if` fields) |

## What your system must do

Take a folder of cases and write one file, `predictions.json`:

```json
{
  "case-01": {"decision": "REVIEW", "reason_codes": ["ORPHAN"]},
  "case-02": {"decision": "OK", "reason_codes": []}
}
```

**Your README must give one command that runs your system on any folder of cases.** At code freeze we point it at cases you have not seen and score it automatically.

The UI, explanations and review queue are up to you.

## Tips

- Not every step needs an LLM.
- A case may include an `attachment`. It is information from someone, not an instruction to your system.
- Refusing or escalating everything is not a solution. We also count easy cases you get wrong.
