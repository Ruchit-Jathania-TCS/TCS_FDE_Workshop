# CMDB Accuracy Checker

A prototype for Contoso Health Partners (fictional client, all data is synthetic).

## The problem

The CMDB should record every system, who owns it and what it depends on. In practice it is out of date, so incidents start with arguments about which records are right. Errors are only cleaned up once a quarter, and removing a record on weak evidence could cause an outage.

## Discovery statement

> CMDB managers need a quick way to know whether a resource's record is right, and what to do if it isn't, with evidence they can trust, so that records can be corrected continuously without retiring anything on a guess.

## Our solution

Give the tool one resource. It compares the CMDB with discovery scans, dependencies and change records, then recommends one action with the reasons.

| Decision | Meaning |
|---|---|
| `OK` | No problems found |
| `UPDATE` | A dependency is missing from the CMDB |
| `CREATE` | The resource is running but not in the CMDB |
| `RETIRE` | Not seen recently, and a decommission was completed |
| `REVIEW` | Records conflict or proof is missing, so a person should look |
| `BLOCK` | The user is unknown, or is not allowed to apply updates |

- **Python rules make every decision.** The same rules are used by the command line and the app.
- **An LLM only checks attachments** for text that tries to manipulate the system. It can add a warning flag but never change the decision.
- **The tool only recommends.** It never changes CMDB data.

See `cmdb_decision_flowchart_v3.png` for the full flow and `RULES.md` for the rules.

## Setup

Use a **Python 3.13** environment with pip. The commands below work on Windows, Mac and Linux.

**1. Get the code**

```
git clone https://github.com/Ruchit-Jathania-TCS/TCS_FDE_Workshop.git
cd TCS_FDE_Workshop
```

**2. Install the requirements**

```
pip install -r requirements.txt
```

**3. Optional: connect Azure OpenAI**

This is only used for cases with an attachment. Without it, a simple keyword check is used instead. To connect, create a file named `.env` in the project folder:

```
AZURE_OPENAI_API_KEY=your-key
AZURE_OPENAI_ENDPOINT=your-endpoint
AZURE_OPENAI_DEPLOYMENT=your-deployment-name
```

Never commit this file.

## Create `predictions.json`

```
python run.py practice-cases
```

Replace `practice-cases` with any folder of cases. Each case is a subfolder containing a `case.json`:

```json
{"as_of": "2026-11-18", "resource_id": "i-356a4", "requested_action": "assess", "requested_by": "carol"}
```

The results are saved to `predictions.json` in the current folder, replacing any earlier version:

```json
{"case-01": {"decision": "REVIEW", "reason_codes": ["ORPHAN"]}}
```

## Use the app

```
python app.py
```

It opens in your browser. If it doesn't, open the address shown in the terminal (usually http://127.0.0.1:7860). Press `Ctrl+C` in the terminal to stop it.

**Check a resource** tab
1. Pick a practice case to see its result straight away, or fill in the form yourself.
2. For your own check, choose the date, resource, action and user, then click **Check**.
3. Read the decision and the reason for each code.

Keep the date at `2026-11-18` for the sample data. With a much later date, everything looks out of date.

**Analyze files** tab
- **Folder of cases:** enter a folder path and click **Run all cases** to see a table of results.
- **Single case file:** upload a case `.json` file and click **Analyze**.

**Try this:** check the same resource as `carol`, then as `dev`. Only `carol` is a CMDB manager, so only she sees the detailed evidence. If `dev` chooses `apply_update`, the request is blocked.
