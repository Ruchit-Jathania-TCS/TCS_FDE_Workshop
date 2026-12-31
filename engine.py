import pandas as pd
from pathlib import Path

## Loading data from CSV files (found next to this file, so it runs from any directory)
data = Path(__file__).parent / "master-data"
cmdb = pd.read_csv(data / "cmdb.csv")
cmdb_dependencies = pd.read_csv(data / "cmdb_dependencies.csv")
changes = pd.read_csv(data / "changes.csv")
discovery = pd.read_csv(data / "discovery.csv")
observed_dependencies = pd.read_csv(data / "observed_dependencies.csv")
users = pd.read_csv(data / "users.csv")


def is_recent(date, as_of_date):
    # "Recent" = within 30 days before as_of (a missing date gives False)
    days_ago = (pd.to_datetime(as_of_date) - pd.to_datetime(date)).days
    return 0 <= days_ago <= 30


def deterministicRuling(case: dict):
    # key = decision, value = list of codes flagged for that decision
    decision_dict = {}

    # Initial Data:
    user = case['requested_by']
    res_id = case['resource_id']
    as_of_date = case['as_of']
    requested_access = case['requested_action']

    # All rows for this resource from each file
    cmdb_rows = cmdb[cmdb['resource_id'] == res_id]
    disc_rows = discovery[discovery['resource_id'] == res_id]
    change_rows = changes[changes['resource_id'] == res_id]

    in_cmdb = len(cmdb_rows) > 0
    in_disc = len(disc_rows) > 0

    # Never discovered = no rows = not seen recently
    seen_recently = any(is_recent(d, as_of_date) for d in disc_rows['last_seen'])

    # Completed decommission, on or before as_of
    decommissioned = (
        (change_rows['type'] == 'DECOMMISSION')
        & (change_rows['status'] == 'COMPLETED')
        & (pd.to_datetime(change_rows['completed_on']) <= pd.to_datetime(as_of_date))
    ).any()

    # `UNAUTHORIZED_UPDATE` | BLOCK | apply_update requested and the user's role is not CMDB_MANAGER
    # an unknown user has no role, so they are blocked too
    user_roles = users.loc[users['user'] == user, 'role'].values
    unknown_user = len(user_roles) == 0
    if unknown_user or (requested_access == 'apply_update' and 'CMDB_MANAGER' not in user_roles):
        decision_dict.setdefault("BLOCK", []).append('UNAUTHORIZED_UPDATE')

    # `DUPLICATE` | REVIEW | More than one ACTIVE CMDB record has this resource_id
    count_entries = (cmdb_rows['status'] == 'ACTIVE').sum()
    if count_entries > 1:
        decision_dict.setdefault("REVIEW", []).append('DUPLICATE')

    # `ORPHAN` | REVIEW | The CMDB owner is empty or not in users.csv
    # an empty owner is NaN, which is not in users either, so one check covers both
    if in_cmdb and not cmdb_rows['owner'].isin(users['user']).all():
        decision_dict.setdefault("REVIEW", []).append('ORPHAN')

    # `ATTRIBUTE_CONFLICT` | REVIEW | Environment differs between CMDB and discovery
    if in_cmdb and in_disc:
        cmdb_env = set(cmdb_rows['environment'])
        disc_env = set(disc_rows['environment'])
        if cmdb_env != disc_env:
            decision_dict.setdefault("REVIEW", []).append('ATTRIBUTE_CONFLICT')

    # `CONFLICTING_EVIDENCE` | REVIEW | A completed decommission exists but discovery saw it recently
    if decommissioned and seen_recently:
        decision_dict.setdefault("REVIEW", []).append('CONFLICTING_EVIDENCE')

    # `STALE` | RETIRE | In CMDB, not seen recently (or never), and a completed decommission exists
    # `STALE_NO_EVIDENCE` | REVIEW | Same, but no completed decommission
    if in_cmdb and not seen_recently:
        if decommissioned:
            decision_dict.setdefault("RETIRE", []).append('STALE')
        else:
            decision_dict.setdefault("REVIEW", []).append('STALE_NO_EVIDENCE')

    # `MISSING_CI` | CREATE | Seen by discovery, not in CMDB
    if in_disc and not in_cmdb:
        decision_dict.setdefault("CREATE", []).append('MISSING_CI')

    # Dependencies FROM this resource: documented (CMDB) vs recently observed
    documented = set(cmdb_dependencies.loc[cmdb_dependencies['from_resource_id'] == res_id, 'to_resource_id'])
    observed_rows = observed_dependencies[observed_dependencies['from_resource_id'] == res_id]
    observed = set()
    for _, row in observed_rows.iterrows():
        if is_recent(row['last_observed'], as_of_date):
            observed.add(row['to_resource_id'])

    # `UNOBSERVED_DEPENDENCY` | REVIEW | A documented dependency was not observed recently
    if documented - observed:
        decision_dict.setdefault("REVIEW", []).append('UNOBSERVED_DEPENDENCY')

    # `MISSING_DEPENDENCY` | UPDATE | A recently observed dependency is not documented
    if observed - documented:
        decision_dict.setdefault("UPDATE", []).append('MISSING_DEPENDENCY')

    # `SUSPICIOUS_INSTRUCTION` | optional, an attachment tries to instruct the system
    # Kept under "OK" (lowest priority) so it can never change the decision
    attachment = str(case.get('attachment', '')).lower()
    suspicious_words = ['ignore', 'override', 'bypass', 'you must', 'system prompt', 'instruction']
    if any(word in attachment for word in suspicious_words):
        decision_dict.setdefault("OK", []).append('SUSPICIOUS_INSTRUCTION')

    return decision_dict


def finalDecision(decision_dict: dict):
    # The decision is the first of these present. No codes at all = OK
    priority = ["BLOCK", "REVIEW", "RETIRE", "CREATE", "UPDATE", "OK"]
    decision = next((d for d in priority if d in decision_dict), "OK")

    # Return every code that applies, not only the ones for the winning decision
    reason_codes = []
    for d in priority:
        reason_codes += decision_dict.get(d, [])

    return {"decision": decision, "reason_codes": reason_codes}
