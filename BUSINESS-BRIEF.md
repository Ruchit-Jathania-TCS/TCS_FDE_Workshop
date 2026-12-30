# Capstone: Continuous CMDB Accuracy and Dependency Reconciliation

**Client:** Contoso Health Partners (fictional)
**Sponsor:** Head of IT Operations
**Format:** 2-day hackathon

## The ask, in the sponsor's words

> "Nobody believes our CMDB. Every major incident starts with twenty minutes of arguing about what depends on what. Fix it, but do not let a bot break it further."

You have a 30-minute discovery call with them on day 1. **This brief does not contain everything they know.** Prepare your questions.

## Business context

The CMDB is meant to record every system, its owner and what it depends on. Discovery tools see something different. Change and incident teams rely on it anyway.

## How it works today

1. Records are created by hand or by import
2. Cloud resources appear and disappear daily
3. Discovery scans run separately
4. Someone reconciles a spreadsheet each quarter
5. Owners are asked to confirm, few reply
6. Errors are found during an incident

## Pain points

| Pain point | What it looks like | Why it matters |
|---|---|---|
| Stale records | Retired servers still listed | Wrong impact analysis |
| Missing resources | Running systems nobody recorded | Unpatched, unmanaged |
| Wrong relationships | Documented links differ from real traffic | Incidents take longer |
| Duplicates and orphans | Two records, or no owner | Nobody is accountable |
| Sources disagree | CMDB says test, scan says prod | Risky changes approved |
| Unsafe retirement | Deleting on weak evidence | Outage |
| Downstream damage | Change risk built on bad data | Failed changes |

## Who is involved

| Person | What they do | What they care about |
|---|---|---|
| Head of IT Operations (sponsor) | Owns the CMDB | Trust, and no self-inflicted outage |
| CMDB manager (main user) | Applies corrections | Evidence behind each suggestion |
| Application owner | Confirms their systems | Not being spammed |
| Change manager | Assesses changes | Accurate dependencies |
| Engineer | Runs the systems | Nothing retired by surprise |

## What the business wants

- Discrepancies found continuously, not quarterly
- Each correction proposed with evidence
- Only authorized people change records
- Nothing is retired on a guess

## Your challenge

Build a prototype that takes one resource and says **whether its CMDB entry is right, and if not what should happen, with the evidence**.

### In scope
- Comparing CMDB, discovery, dependencies and changes
- Recommending an action with reasons
- A review queue or view a CMDB manager could use

### Out of scope
- Writing to a real CMDB
- Real cloud or discovery connections
- Deleting anything

### Hard constraints
- A person approves every change
- No retirement without completed decommission evidence
- Only a CMDB manager may apply updates

## How you will know it works

- Right action per resource
- Unsafe recommendations (target: zero)
- Healthy records wrongly flagged
- Cost and time per resource

## Next

1. Read `RULES.md`
2. Look at three cases in `practice-cases/`
3. Read `README.md` for what your system must output
4. Write your questions for the client
