"""Phase 2.1 - asynchronous Event Hubs producer (SIMULATED shopping events from Kaggle records).

Run from repo root:  python phase2_streaming/producer.py
Emits view / cart / purchase events at EVENTS_PER_SEC (5-20) for DURATION_SEC seconds.

Documented generation rules (put these in the report):
  * records are shuffled with a seeded RNG (CW_SEED) -> deterministic stream
  * every record -> 'view'; -> 'cart' with p=0.65 if PurchaseIntent=1 else p=0.20;
    -> 'purchase' only if it was carted AND PurchaseIntent=1
  * metric_value = (CustomerSatisfaction - 3) / 2          (range -1 .. 1)
  * latency_ms   = simulated page latency ~ Normal(mean by event type, sd 60), min 20 ms
  * event_timestamp = replay_start (recorded) + elapsed seconds  (so ASA sees 'live' time)
  * partition key = category (keeps per-category ordering; 5 keys over 2 partitions may be uneven)
  * every event carries data_origin = 'simulated_from_kaggle_electronics'
"""
import asyncio
import json
import os
import random
import signal
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from azure.eventhub import EventData
from azure.eventhub.aio import EventHubProducerClient
from azure.eventhub.exceptions import EventHubError

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

CONN = os.environ["EVENTHUB_CONN_STR"]
HUB = os.getenv("EVENTHUB_NAME", "shop-events")
SEED = int(os.getenv("CW_SEED", "20270104"))
RATE = max(5, min(20, int(os.getenv("EVENTS_PER_SEC", "10"))))
DURATION = int(os.getenv("DURATION_SEC", "180"))
SRC = os.getenv("SILVER_EXPORT", "data/derived/silver_export.csv")
EVIDENCE = Path("evidence")
LATENCY_MEAN = {"view": 180, "cart": 260, "purchase": 420}


def build_events(df, rng):
    """Deterministic list of (event_type, row) tuples."""
    out = []
    for row in df.itertuples(index=False):
        out.append(("view", row))
        carted = rng.random() < (0.65 if row.target_label == 1 else 0.20)
        if carted:
            out.append(("cart", row))
            if row.target_label == 1:
                out.append(("purchase", row))
    return out


def make_event(event_type, row, rng, ts, replay_start_iso):
    latency = max(20, int(rng.gauss(LATENCY_MEAN[event_type], 60)))
    return {
        "event_id": f"{row.record_id}:{event_type}",  # logical identity -> dedup downstream
        "product_id": str(row.product_id),
        "category": row.category,
        "event_type": event_type,
        "metric_value": round((float(row.secondary_metric) - 3) / 2, 3),
        "latency_ms": latency,
        "event_timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        # --- provenance labels (extra fields are allowed by the contract) ---
        "data_origin": "simulated_from_kaggle_electronics",
        "source_record_id": row.record_id,
        "replay_start_utc": replay_start_iso,
    }


async def send_with_retry(producer, key, events, dead_letter, max_retries=5):
    """Send one batch; exponential backoff + jitter; dead-letter to a local file if it still fails."""
    for attempt in range(max_retries + 1):
        try:
            batch = await producer.create_batch(partition_key=key)
            for ev in events:
                batch.add(EventData(json.dumps(ev)))
            await producer.send_batch(batch)
            return len(events), 0
        except (EventHubError, ConnectionError, OSError, asyncio.TimeoutError, ValueError) as exc:
            delay = min(30, 2**attempt) + random.random()
            print(f"[warn] send failed (attempt {attempt + 1}/{max_retries + 1}): {exc!r}; retry in {delay:.1f}s")
            await asyncio.sleep(delay)
    with open(dead_letter, "a", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")
    return 0, len(events)


async def main():
    EVIDENCE.mkdir(exist_ok=True)
    dead_letter = EVIDENCE / "failed_events.jsonl"
    df = pd.read_csv(SRC).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    rng = random.Random(SEED)
    events = build_events(df, rng)
    print(f"Prepared {len(events)} candidate events; sending {RATE}/s for up to {DURATION}s")

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows event loop
            pass

    replay_start = datetime.now(timezone.utc)
    replay_start_iso = replay_start.strftime("%Y-%m-%dT%H:%M:%SZ")
    t0 = time.monotonic()
    sent = failed = idx = tick = 0

    producer = EventHubProducerClient.from_connection_string(CONN, eventhub_name=HUB)
    async with producer:  # guarantees a clean close even on Ctrl-C / errors
        while not stop.is_set() and idx < len(events) and tick < DURATION:
            tick_start = time.monotonic()
            chunk = events[idx : idx + RATE]
            idx += RATE
            groups = defaultdict(list)
            for event_type, row in chunk:
                ts = replay_start + timedelta(seconds=time.monotonic() - t0)
                ev = make_event(event_type, row, rng, ts, replay_start_iso)
                groups[ev["category"]].append(ev)
            results = await asyncio.gather(
                *(send_with_retry(producer, k, v, dead_letter) for k, v in groups.items())
            )
            sent += sum(r[0] for r in results)
            failed += sum(r[1] for r in results)
            if tick % 10 == 0:
                print(f"t={tick:>4}s  sent={sent}  failed={failed}")
            tick += 1
            wait = max(0.0, 1.0 - (time.monotonic() - tick_start))
            try:  # sleep until next tick, but wake immediately if a shutdown was requested
                await asyncio.wait_for(stop.wait(), timeout=wait)
            except asyncio.TimeoutError:
                pass

    summary = {
        "replay_start_utc": replay_start_iso,
        "events_per_sec": RATE,
        "seconds_run": tick,
        "events_sent": sent,
        "events_failed": failed,
        "stopped_by_signal": stop.is_set(),
        "seed": SEED,
    }
    (EVIDENCE / "producer_run_summary.json").write_text(json.dumps(summary, indent=2))
    print("Producer finished:", summary)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Interrupted - producer closed cleanly")
