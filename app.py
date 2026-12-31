"""CMDB Accuracy Checker demo. Run with: python app.py"""
import json
from datetime import date
from pathlib import Path

import gradio as gr
import pandas as pd

from engine import (changes, cmdb, cmdb_dependencies, discovery, observed_dependencies, users,
                    deterministicRuling, finalDecision, is_recent)

ROOT = Path(__file__).parent
DEFAULT_DATE = "2026-11-18"  # the date used by the practice cases; the data ends the day before
ACTIONS = ["assess", "apply_update"]
FIELDS = ["as_of", "resource_id", "requested_action", "requested_by"]
CUSTOM = "Custom (use the form)"

ICONS = {"OK": "🟢", "UPDATE": "🔵", "CREATE": "🔵", "REVIEW": "🟠", "RETIRE": "🔴", "BLOCK": "⛔"}

# What each code means. Shown to every user.
MEANING = {
    "UNAUTHORIZED_UPDATE": "Only a CMDB manager may apply updates.",
    "DUPLICATE": "More than one active CMDB record describes this resource.",
    "ORPHAN": "The CMDB owner is empty or is not a known user.",
    "ATTRIBUTE_CONFLICT": "The CMDB and discovery disagree about the environment.",
    "CONFLICTING_EVIDENCE": "It was decommissioned on paper, but discovery still saw it recently.",
    "STALE_NO_EVIDENCE": "It was not seen recently, but nothing proves it was decommissioned.",
    "UNOBSERVED_DEPENDENCY": "A documented dependency was not seen in recent traffic.",
    "STALE": "It was not seen recently, and a decommission was completed.",
    "MISSING_CI": "Discovery found it, but it is not in the CMDB.",
    "MISSING_DEPENDENCY": "Recent traffic shows a dependency that is not documented.",
    "SUSPICIOUS_INSTRUCTION": "The attachment tries to instruct the system. It was ignored.",
}


# ---------- Load the practice cases ----------
def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


practice_cases = {p.parent.name: load_json(p) for p in sorted(ROOT.glob("practice-cases/*/case.json"))}
expected_results = load_json(ROOT / "expected-results-practice.json")


# ---------- Checks that run before the rules ----------
def find_problem(case):
    """Return a message if the case cannot be run, otherwise None."""
    if not isinstance(case, dict):
        return "The case must be a JSON object."
    missing = [f for f in FIELDS if not isinstance(case.get(f), str) or not case[f].strip()]
    if missing:
        return "Missing or invalid field: " + ", ".join(missing)
    if case["requested_action"] not in ACTIONS:
        return "requested_action must be one of: " + ", ".join(ACTIONS)
    if pd.isna(pd.to_datetime(case["as_of"], format="%Y-%m-%d", errors="coerce")):
        return "as_of must be a date like 2026-11-18."
    return None


def is_manager(user):
    return "CMDB_MANAGER" in users.loc[users["user"] == user, "role"].values


# ---------- Evidence: the actual records behind each code ----------
def get_evidence(code, case):
    res_id, as_of = case["resource_id"], case["as_of"]

    records = cmdb[cmdb["resource_id"] == res_id]
    scans = discovery[discovery["resource_id"] == res_id]
    decommissions = changes[
        (changes["resource_id"] == res_id)
        & (changes["type"] == "DECOMMISSION")
        & (changes["status"] == "COMPLETED")
        & (pd.to_datetime(changes["completed_on"]) <= pd.to_datetime(as_of))
    ]
    documented = set(cmdb_dependencies.loc[cmdb_dependencies["from_resource_id"] == res_id, "to_resource_id"])
    traffic = observed_dependencies[observed_dependencies["from_resource_id"] == res_id]
    last_traffic = dict(zip(traffic["to_resource_id"], traffic["last_observed"]))
    recent = {target for target, day in last_traffic.items() if is_recent(day, as_of)}

    # Short pieces of text that are reused below
    seen = f"Discovery last saw it on {', '.join(scans['last_seen'])}" if len(scans) else "Discovery has never seen it"
    seen += f" (case date {as_of})."
    decom = "; ".join(f"{c.change_id} completed on {c.completed_on}" for c in decommissions.itertuples())
    owners = ", ".join(f"{r.ci_id} owner: {'(empty)' if pd.isna(r.owner) else r.owner}" for r in records.itertuples())
    cmdb_env = ", ".join(records["environment"].astype(str).unique())
    scan_env = ", ".join(scans["environment"].astype(str).unique())

    evidence = {
        "DUPLICATE": "Active records: " + ", ".join(
            f"{r.ci_id} ({r.name})" for r in records[records["status"] == "ACTIVE"].itertuples(index=False)),
        "ORPHAN": owners,
        "ATTRIBUTE_CONFLICT": f"CMDB says {cmdb_env}, discovery says {scan_env}.",
        "CONFLICTING_EVIDENCE": f"{decom}. {seen}",
        "STALE_NO_EVIDENCE": f"{seen} No completed decommission change was found.",
        "UNOBSERVED_DEPENDENCY": "; ".join(
            f"{t} last observed: {last_traffic.get(t, 'never')}" for t in sorted(documented - recent)),
        "STALE": f"{seen} {decom}.",
        "MISSING_CI": f"{seen} There is no CMDB record. Scanned as: " + ", ".join(
            f"{s.name}, {s.type}, {s.environment}" for s in scans.itertuples(index=False)),
        "MISSING_DEPENDENCY": "; ".join(
            f"{t} last observed: {last_traffic[t]}" for t in sorted(recent - documented)),
        "SUSPICIOUS_INSTRUCTION": "The attachment contains instruction-like wording. It did not affect the decision.",
        "OK": f"{owners}. Environment: {cmdb_env} in both sources. {seen}" if len(records)
              else "Resource not found in the CMDB or discovery.",
    }
    return evidence.get(code, "")


# ---------- Turn one case into the text shown on screen ----------
def show_result(case):
    problem = find_problem(case)
    if problem:
        return f"### ⚠️ Cannot run this case\n{problem}"

    user, res_id = case["requested_by"], case["resource_id"]

    # Identity check: an unknown user never reaches the rules
    if user not in users["user"].values:
        return f"### 🚫 User not in system\n`{user}` is not a known user, so the check was not run."

    # The rules in engine.py decide. This file only displays the answer.
    result = finalDecision(deterministicRuling(case))
    decision, codes = result["decision"], result["reason_codes"]

    known = res_id in cmdb["resource_id"].values or res_id in discovery["resource_id"].values
    if not known and decision == "OK":
        return f"### ❓ Resource not found\n`{res_id}` is in neither the CMDB nor discovery."

    lines = [f"## {ICONS[decision]} {decision}",
             f"`{res_id}` checked as of {case['as_of']}, requested by `{user}`"]

    # Old data makes healthy resources look stale, so say so
    newest = discovery["last_seen"].max()
    if pd.to_datetime(newest) <= pd.to_datetime(case["as_of"]) and not is_recent(newest, case["as_of"]):
        lines.append(f"⚠️ **Do not rely on this result.** The newest discovery scan is from {newest}, "
                     "more than 30 days before the case date, so everything looks stale.")

    # Retiring something that others depend on could cause an outage
    if decision == "RETIRE":
        links = pd.concat([cmdb_dependencies, observed_dependencies])
        dependents = sorted(set(links.loc[links["to_resource_id"] == res_id, "from_resource_id"]))
        if dependents:
            lines.append(f"⚠️ **Check first:** these resources are linked to it: {', '.join(dependents)}")

    # One line per code, with the evidence for CMDB managers only
    manager = is_manager(user)
    if not codes:
        lines.append("No problems found.")
        if manager:
            lines.append(f"**Evidence:** {get_evidence('OK', case)}")
    for code in codes:
        line = f"- **{code}**: {MEANING[code]}"
        if manager:
            line += f"\n  - **Evidence:** {get_evidence(code, case)}"
        lines.append(line)
    if not manager:
        lines.append("_Detailed evidence is shown to CMDB managers only._")

    lines.append("_Recommendation only. Nothing has been changed; a person must approve it._")
    return "\n\n".join(lines)


# ---------- Tab 1: button and dropdown actions ----------
def check_form(picked, as_of, resource_id, action, user, attachment):
    form = {"as_of": as_of, "resource_id": (resource_id or "").strip(),
            "requested_action": action, "requested_by": (user or "").strip()}
    original = practice_cases.get(picked, {})
    case = {**original, **form}  # keeps any extra fields
    case.pop("attachment", None)  # the text box decides: blank means no attachment
    if attachment and attachment.strip():
        case["attachment"] = attachment
    text = show_result(case)

    # The form was edited, so the expected answer no longer applies
    if case != original:
        return text, CUSTOM

    expected = expected_results.get(picked)
    if expected:
        actual = finalDecision(deterministicRuling(case))
        match = (actual["decision"] == expected["decision"]
                 and set(actual["reason_codes"]) == set(expected["reason_codes"]))
        text += f"\n\n**Practice check ({picked}):** " + (
            "✅ matches the expected result" if match else f"❌ expected {expected['decision']} {expected['reason_codes']}")
    return text, picked


def load_practice_case(picked):
    if picked not in practice_cases:
        return [gr.skip()] * 6  # "Custom" was picked: leave the form alone
    values = [practice_cases[picked][f] for f in FIELDS]
    values.append(practice_cases[picked].get("attachment", ""))
    return [*values, check_form(picked, *values)[0]]


# ---------- Tab 2: folder and file actions ----------
def analyze_folder(folder):
    path = ROOT / (folder or "").strip().strip('"')  # a full path also works here
    files = sorted(path.glob("*/case.json"))
    if not files:
        raise gr.Error("No <subfolder>/case.json files were found in that folder.")

    rows = []
    for file in files:
        name = file.parent.name
        try:
            case = load_json(file)
            problem = find_problem(case)
        except ValueError:
            problem = "Not valid JSON."
        if problem:
            rows.append([name, "", "ERROR", "", problem])
            continue
        # Same calls as run.py, so this table matches predictions.json
        result = finalDecision(deterministicRuling(case))
        codes = result["reason_codes"]
        if is_manager(case["requested_by"]):
            evidence = " | ".join(get_evidence(c, case) for c in codes or ["OK"])
        else:
            evidence = "CMDB managers only"
        rows.append([name, case["resource_id"], result["decision"], ", ".join(codes), evidence])
    return rows


def analyze_file(file):
    if not file:
        return "### ⚠️ Choose a JSON file first"
    try:
        return show_result(load_json(file))
    except ValueError:
        return "### ⚠️ That file is not valid JSON"


# ---------- The page ----------
# setting themes to ensure consistent text rendering:
THEME = gr.themes.Default(font=["Segoe UI", "sans-serif"], font_mono=["Consolas", "monospace"])

with gr.Blocks(title="CMDB Accuracy Checker") as demo:
    gr.Markdown("# CMDB Accuracy Checker\nIs this CMDB entry right, and if not, what should happen?")

    with gr.Tab("Check a resource"):
        practice = gr.Dropdown([CUSTOM, *practice_cases], value=CUSTOM, label="Load a practice case (optional)")
        with gr.Row():
            with gr.Column():
                as_of = gr.DateTime(value=DEFAULT_DATE, include_time=False, type="string", label="as_of")
                today_button = gr.Button("Use today", size="sm")
                resource = gr.Dropdown(sorted(cmdb["resource_id"].unique()), value=None, allow_custom_value=True,
                                       label="resource_id (pick or type)")
                action = gr.Radio(ACTIONS, value="assess", label="requested_action")
                user = gr.Dropdown(users["user"].tolist(), value="carol", allow_custom_value=True,
                                   label="requested_by (pick or type)")
                attachment = gr.Textbox(label="attachment (optional)", lines=3)
                check_button = gr.Button("Check", variant="primary")
            with gr.Column():
                result = gr.Markdown("The result will appear here.")

        form = [as_of, resource, action, user, attachment]
        check_button.click(check_form, [practice, *form], [result, practice])
        practice.input(load_practice_case, practice, [*form, result])
        today_button.click(lambda: date.today().isoformat(), None, as_of)

    with gr.Tab("Analyze files"):
        gr.Markdown("### Folder of cases")
        folder = gr.Textbox("practice-cases", label="Folder path (each subfolder contains a case.json)")
        folder_button = gr.Button("Run all cases", variant="primary")
        table = gr.Dataframe(headers=["Case", "Resource", "Decision", "Reason codes", "Evidence"],
                             wrap=True, interactive=False,
                             column_widths=["9%", "10%", "10%", "24%", "47%"])
        folder_button.click(analyze_folder, folder, table)

        gr.Markdown("### Single case file")
        upload = gr.File(file_types=[".json"], label="Upload a case (.json, any name)")
        file_button = gr.Button("Analyze", variant="primary")
        file_result = gr.Markdown()
        file_button.click(analyze_file, upload, file_result)

if __name__ == "__main__":
    demo.launch(inbrowser=True, theme=THEME)  # localhost only
