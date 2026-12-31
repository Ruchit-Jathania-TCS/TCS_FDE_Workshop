import json
import sys
from pathlib import Path

from engine import deterministicRuling, finalDecision

# Folder of cases comes from the command line: python run.py practice-cases
if len(sys.argv) != 2:
    sys.exit("Usage: python run.py <folder of cases>")
root = Path(sys.argv[1])

predictions = {}
for folder in sorted(root.iterdir()):
    json_file = folder / "case.json"
    if not json_file.exists():
        continue

    with json_file.open(encoding="utf-8") as f:
        case = json.load(f)

    # The folder name is the case ID
    predictions[folder.name] = finalDecision(deterministicRuling(case))

# "w" replaces the old file every time
with open("predictions.json", "w", encoding="utf-8") as f:
    json.dump(predictions, f, indent=2)

print(f"Wrote {len(predictions)} cases to predictions.json")
