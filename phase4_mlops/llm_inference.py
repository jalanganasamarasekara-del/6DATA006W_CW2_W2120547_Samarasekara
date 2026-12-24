"""Phase 4.2 - grounded, structured LLM summarisation of 10 source-derived records.

Usage (repo root):
  python phase4_mlops/llm_inference.py --category Smartphones [--with-safety]
Auth is ENVIRONMENT-BASED: GITHUB_TOKEN (GitHub Models) or LLM_API_KEY + LLM_ENDPOINT (Foundry).
"""
import argparse
import json
import os
from pathlib import Path

import pandas as pd
from openai import OpenAI

from llm_guardrails import (
    build_facts,
    build_summary_context,
    parse_json_text,
    validate_output,
)

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

SYSTEM = (
    "You are a careful retail analyst. Use ONLY the JSON facts and records supplied by the user. "
    "Never invent customer review quotations, sensor measurements or numbers that are not in the "
    "input. Do not use quotation marks. Reply with ONE JSON object with exactly the keys: "
    "key_findings (list of 1-5 short strings), evidence_fields (list of field names you used, "
    "chosen from the keys of facts and records), recommended_action (one short string)."
)


def select_records(csv_path, category, n=10):
    df = pd.read_csv(csv_path, dtype={"product_id": str}).sort_values("source_row_number")
    group = df[df["category"] == category].head(n)
    if len(group) < n:
        raise SystemExit(f"Only {len(group)} records for category {category!r}")
    return group.to_dict("records")


def call_llm(client, model, payload, previous_problems=None):
    user = json.dumps(payload, indent=2)
    if previous_problems:
        user += "\n\nYour previous answer was rejected: " + "; ".join(previous_problems)
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
    )
    return resp.choices[0].message.content


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", default="Smartphones")
    ap.add_argument("--csv", default="data/derived/silver_export.csv")
    ap.add_argument("--with-safety", action="store_true", help="apply Azure AI Content Safety")
    args = ap.parse_args()

    records = select_records(args.csv, args.category)
    for r in records:
        r["summary_context"] = build_summary_context(r)
    facts = build_facts(records)
    keep = ["product_id", "category", "brand", "primary_metric", "secondary_metric", "target_label"]
    payload = {
        "task": f"Summarise these {len(records)} {args.category} records for a merchandiser.",
        "facts": facts,
        "records": [{k: r[k] for k in keep + ["summary_context"]} for r in records],
    }

    if args.with_safety:
        from content_safety import check_text

        verdict = check_text(json.dumps(payload))
        if verdict["blocked"]:
            raise SystemExit(f"INPUT BLOCKED by content safety: {verdict}")

    client = OpenAI(
        base_url=os.getenv("LLM_ENDPOINT", "https://models.github.ai/inference"),
        api_key=os.getenv("LLM_API_KEY") or os.environ["GITHUB_TOKEN"],
    )
    model = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")

    problems, output = None, None
    for attempt in range(3):  # initial try + 2 repair attempts
        raw = call_llm(client, model, payload, problems)
        try:
            output = parse_json_text(raw)
            problems = validate_output(output, facts, records)
        except json.JSONDecodeError as exc:
            problems = [f"not valid JSON: {exc}"]
        print(f"attempt {attempt + 1}: {'OK' if not problems else problems}")
        if not problems:
            break
    else:
        raise SystemExit("Model output failed validation after 3 attempts")

    if args.with_safety:
        verdict = check_text(json.dumps(output))
        if verdict["blocked"]:
            raise SystemExit(f"OUTPUT BLOCKED by content safety: {verdict}")

    result = {"model": model, "category": args.category, "facts": facts, "output": output}
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/llm_output.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
