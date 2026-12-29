"""Phase 4.2 - grounded, structured LLM summarisation of 10 source-derived records.

Usage (repo root):
  python phase4_mlops/llm_inference.py --category Smartphones [--with-safety]

Auth is ENVIRONMENT-BASED (nothing is hard-coded):
  GitHub Models : LLM_ENDPOINT=https://models.github.ai/inference  + GITHUB_TOKEN
  Foundry       : LLM_ENDPOINT=https://<resource>.openai.azure.com/openai/v1/ + LLM_API_KEY + LLM_MODEL=<deployment>
Optional switches: LLM_JSON_MODE=1 (ask for response_format=json_object), LLM_TEMPERATURE=0 | none
"""
import argparse
import json
import os
import re
from pathlib import Path

import pandas as pd
from openai import OpenAI, APIStatusError, APIConnectionError

from llm_guardrails import (
    build_facts,
    build_summary_context,
    parse_json_text,
    validate_output,
)

try:
    from dotenv import load_dotenv

    load_dotenv(".env", override=True)  # values in .env win over stale exports in the terminal
except ImportError:
    pass

SYSTEM = (
    "You are a careful retail analyst. Use ONLY the JSON facts and records supplied. "
    "Never invent customer review quotations, measurements, statistics or business figures. "
    "Do not mention product IDs or introduce numerical values in your findings. "
    "Describe trends using the supplied aggregate facts and record attributes. "
    "Do not use quotation marks. Reply with ONE JSON object with exactly these keys: "
    "key_findings (list of 1-5 short strings), evidence_fields (list of field names "
    "chosen from the supplied facts and records), recommended_action (one short string). "
    "Return only the JSON object, with no explanation before or after it."
)


def select_records(csv_path, category, n=10):
    df = pd.read_csv(csv_path, dtype={"product_id": str}).sort_values("source_row_number")
    group = df[df["category"] == category].head(n)
    if len(group) < n:
        raise SystemExit(f"Only {len(group)} records for category {category!r}")
    return group.to_dict("records")


def strip_non_json_wrappers(text):
    """Remove <think> blocks and code fences, then keep only the outermost {...} object."""
    if not text:
        return ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:  # drop chatter some small models add around the JSON
        text = text[start : end + 1]
    return text


def call_llm(client, model, payload, previous_problems=None, use_json_mode=False, temperature=0.0):
    user = json.dumps(payload, indent=2)
    if previous_problems:
        user += (
            "\n\nYour previous answer failed validation. "
            "Correct the JSON structure and grounding. "
            "Do not repeat validation-error numbers or introduce new numerical values."
        )

    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user},
        ],
    }
    if temperature is not None:  # some models only accept their default temperature
        kwargs["temperature"] = temperature
    if use_json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        resp = client.chat.completions.create(**kwargs)
    except APIStatusError as exc:
        raise RuntimeError(
            f"APIStatusError ({exc.status_code}) request_id={getattr(exc, 'request_id', None)} "
            f"model={model!r} base_url={str(client.base_url)!r} use_json_mode={use_json_mode}: {exc.body}"
        ) from exc
    except APIConnectionError as exc:
        raise RuntimeError(f"Could not reach {str(client.base_url)!r}: check LLM_ENDPOINT and your network") from exc

    if isinstance(resp, str):
        raise SystemExit(
            "LLM endpoint returned plain text, not JSON (check LLM_ENDPOINT, LLM_MODEL, token): "
            + resp[:300]
        )
    return strip_non_json_wrappers(resp.choices[0].message.content or "")


def build_client():
    endpoint = os.environ["LLM_ENDPOINT"].rstrip("/")
    api_key = os.environ["LLM_API_KEY"]

    return OpenAI(
        base_url=endpoint,
        api_key=api_key,
        timeout=60
    )


def ask_with_adaptation(client, model, payload, problems, opts):
    """Call the model; if it rejects an OPTIONAL parameter, drop that parameter and retry."""
    for _ in range(3):
        try:
            return call_llm(client, model, payload, problems, opts["json_mode"], opts["temperature"])
        except RuntimeError as exc:
            msg = str(exc).lower()
            if opts["json_mode"] and "response_format" in msg:
                print("[info] model rejected response_format -> retrying without JSON mode")
                opts["json_mode"] = False
            elif opts["temperature"] is not None and "temperature" in msg:
                print("[info] model rejected temperature -> retrying with its default")
                opts["temperature"] = None
            else:
                raise SystemExit(str(exc)) from exc
    raise SystemExit("Model kept rejecting the request parameters")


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

    check_text = None
    if args.with_safety:
        from content_safety import check_text

        verdict = check_text(json.dumps(payload))
        if verdict["blocked"]:
            raise SystemExit(f"INPUT BLOCKED by content safety: {verdict}")

    client = build_client()
    model = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")
    temp_env = os.getenv("LLM_TEMPERATURE", "0")
    opts = {
        "json_mode": os.getenv("LLM_JSON_MODE", "0") == "1",
        "temperature": None if temp_env.lower() == "none" else float(temp_env),
    }

    problems, output = None, None
    for attempt in range(3):  # initial try + 2 repair attempts
        raw = ask_with_adaptation(client, model, payload, problems, opts)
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
