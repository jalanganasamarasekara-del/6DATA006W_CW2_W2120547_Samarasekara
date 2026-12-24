"""Phase 2.3 - Blob-triggered Azure Function (Python v2 model) validating ASA window files.

Thresholds are COURSEWORK thresholds, not observed operational policy:
  ODD: alert when AvgMetricValue < 0  (low normalised customer satisfaction in a 10 s window)
"""
import json
import logging
import os

import azure.functions as func

app = func.FunctionApp()

ODD_LOW_SATISFACTION_THRESHOLD = 0.0


def parse_window_records(text):
    """ASA 'line separated' JSON -> list of dicts. Tolerates a JSON array and partial last lines."""
    text = text.strip().lstrip("\ufeff")
    if not text:
        return [], 0
    if text.startswith("["):
        return json.loads(text), 0
    records, bad = [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            bad += 1  # e.g. a half-written last line while ASA is still appending
    return records, bad


# Trigger source is chosen by an app setting so you do not need to edit code:
#   BLOB_TRIGGER_SOURCE unset / "polling" -> classic polling blob trigger (Linux Consumption)
#   BLOB_TRIGGER_SOURCE = "EventGrid"     -> Event Grid blob trigger (REQUIRED on Flex Consumption)
if os.getenv("BLOB_TRIGGER_SOURCE", "polling").lower() == "eventgrid":
    blob_trigger = app.blob_trigger(
        arg_name="blob",
        path="streaming-sink/{name}",
        connection="SINK_STORAGE_CONNECTION",
        source="EventGrid",
    )
else:
    blob_trigger = app.blob_trigger(
        arg_name="blob", path="streaming-sink/{name}", connection="SINK_STORAGE_CONNECTION"
    )


@blob_trigger
def validate_window_file(blob: func.InputStream):
    records, bad = parse_window_records(blob.read().decode("utf-8"))
    alerts = 0
    for rec in records:
        avg = rec.get("AvgMetricValue")
        if avg is not None and avg < ODD_LOW_SATISFACTION_THRESHOLD:
            alerts += 1
            payload = {
                "alert_type": "LOW_CUSTOMER_SATISFACTION_WINDOW",
                "category": rec.get("category"),
                "window_end": rec.get("window_end"),
                "AvgMetricValue": avg,
                "EventVolume": rec.get("EventVolume"),
                "MaxLatencyMs": rec.get("MaxLatencyMs"),
                "threshold": ODD_LOW_SATISFACTION_THRESHOLD,
                "threshold_note": "coursework threshold, not operational policy",
                "blob": blob.name,
                # same alert may be re-evaluated when ASA appends to the blob -> dedup downstream
                "dedup_key": f"{blob.name}|{rec.get('category')}|{rec.get('window_end')}",
            }
            logging.warning("ALERT %s", json.dumps(payload))
    logging.info(
        "WINDOW_FILE_PROCESSED %s",
        json.dumps({"blob": blob.name, "records": len(records), "malformed_lines": bad, "alerts": alerts}),
    )
