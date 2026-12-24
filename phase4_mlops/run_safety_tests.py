"""Phase 4.3 - run benign + adversarial prompts through Azure AI Content Safety and tabulate."""
import json
from pathlib import Path

from content_safety import check_text

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

tests = json.loads(Path(__file__).with_name("safety_tests.json").read_text())
rows = ["| id | kind | severities | blocked | expected | pass |", "|---|---|---|---|---|---|"]
for t in tests:
    verdict = check_text(t["prompt"])
    ok = verdict["blocked"] == t["expect_blocked"]
    rows.append(
        f"| {t['id']} | {t['kind']} | {verdict['severities']} | {verdict['blocked']} "
        f"| {t['expect_blocked']} | {'PASS' if ok else 'REVIEW'} |"
    )
table = "\n".join(rows)
print(table)
Path("evidence").mkdir(exist_ok=True)
Path("evidence/content_safety_results.md").write_text(table)
