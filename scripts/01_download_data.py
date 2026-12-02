"""
01_download_data.py
-------------------
Downloads the Olist Brazilian E-Commerce dataset (Kaggle "Brazilian E-Commerce
Public Dataset by Olist") and saves the raw CSVs to data/raw/.

Source mirror  : https://github.com/cmcouto-silva/olist-db
Original source: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

GitHub serves this mirror slowly on a single connection, so each file is
fetched as parallel HTTP range requests (8 workers, 2 MiB chunks). Completed
chunks are recorded in a sidecar JSON, so an interrupted run resumes instead
of starting over.

Run:  python scripts/01_download_data.py
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://raw.githubusercontent.com/cmcouto-silva/olist-db/main/data/olist-ecommerce/"

# name -> expected byte size on the mirror (completeness check)
FILES = {
    "olist_customers_dataset.csv": 9_033_957,
    "olist_geolocation_dataset.csv": 61_273_863,
    "olist_order_items_dataset.csv": 15_438_671,
    "olist_order_payments_dataset.csv": 5_777_138,
    "olist_order_reviews_dataset.csv": 14_409_007,
    "olist_orders_dataset.csv": 17_654_914,
    "olist_products_dataset.csv": 2_379_446,
    "olist_sellers_dataset.csv": 174_703,
    "product_category_name_translation.csv": 2_613,
}

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

CHUNK = 2 << 20      # 2 MiB per range request
WORKERS = 8
ATTEMPTS = 6


def fetch_chunk(url: str, start: int, end: int) -> bytes:
    last: Exception | None = None
    for attempt in range(ATTEMPTS):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "olist-case-study", "Range": f"bytes={start}-{end}"}
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            if len(data) == end - start + 1:
                return data
            last = IOError(f"short read {len(data)} of {end - start + 1}")
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(min(2 * (attempt + 1), 10))
    raise IOError(f"chunk {start}-{end} failed: {last}")


def download(name: str, size: int) -> None:
    dest = RAW / name
    part = dest.with_suffix(dest.suffix + ".part")
    side = dest.with_suffix(dest.suffix + ".chunks.json")

    if dest.exists() and dest.stat().st_size == size:
        print(f"[skip] {name} already complete")
        return

    done: set[int] = set()
    if side.exists() and part.exists():
        try:
            state = json.loads(side.read_text())
            if state.get("size") == size:
                done = set(state.get("done", []))
                print(f"[resume] {name}: {len(done)} chunks already fetched")
        except (json.JSONDecodeError, OSError):
            done = set()

    offsets = list(range(0, size, CHUNK))
    todo = [o for o in offsets if o not in done]
    part.touch(exist_ok=True)
    url = BASE + name
    started = time.time()
    fetched = 0

    with open(part, "r+b") as fh, ThreadPoolExecutor(max_workers=WORKERS) as pool:
        fh.truncate(size)
        futures = {
            pool.submit(fetch_chunk, url, off, min(off + CHUNK - 1, size - 1)): off
            for off in todo
        }
        for i, fut in enumerate(futures):
            off = futures[fut]
            data = fut.result()
            fh.seek(off)
            fh.write(data)
            fetched += len(data)
            done.add(off)
            if i % 10 == 0:
                fh.flush()
                side.write_text(json.dumps({"size": size, "done": sorted(done)}))
                pct = 100 * (len(done) / len(offsets))
                print(f"       {name}: {pct:5.1f}%", end="\r", flush=True)
        fh.flush()

    if part.stat().st_size == size:
        part.replace(dest)
        side.unlink(missing_ok=True)
        rate = (size - fetched) / 1024 if False else size / 1024 / max(time.time() - started, 0.1)
        print(f"[ok  ] {name} ({size:,} bytes, {rate:,.0f} KB/s)" + " " * 20)
    else:
        raise SystemExit(f"Size mismatch for {name}: {part.stat().st_size:,} != {size:,}")


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, size in FILES.items():
        download(name, size)
    print(f"\nRaw files ready in {RAW}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
