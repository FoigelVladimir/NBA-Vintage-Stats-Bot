"""Resume-fetch the pinned public Player Totals CSV into ignored staging."""
from pathlib import Path
import hashlib

import requests

VERSION = 56
EXPECTED_BYTES = 4_492_015
URL = "https://www.kaggle.com/api/v1/datasets/download/sumitrodatta/nba-aba-baa-stats"
DESTINATION = Path(__file__).resolve().parents[1] / "nba_bot/data/staging/sumitrodatta-v56-Player-Totals.csv"


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    current = DESTINATION.stat().st_size if DESTINATION.exists() else 0
    if current > EXPECTED_BYTES:
        raise ValueError("Staged CSV exceeds published size")
    if current < EXPECTED_BYTES:
        with requests.get(
            URL,
            params={"filename": "Player Totals.csv", "datasetVersionNumber": VERSION},
            headers={"Range": f"bytes={current}-{EXPECTED_BYTES - 1}"},
            stream=True,
            timeout=(30, 90),
        ) as response:
            response.raise_for_status()
            expected_range = f"bytes {current}-{EXPECTED_BYTES - 1}/{EXPECTED_BYTES}"
            if response.status_code != 206 or response.headers.get("Content-Range") != expected_range:
                raise ValueError("Unexpected source byte range")
            with DESTINATION.open("ab") as output:
                for block in response.iter_content(chunk_size=1024 * 1024):
                    if block:
                        output.write(block)
    if DESTINATION.stat().st_size != EXPECTED_BYTES:
        raise ValueError("Download incomplete")
    digest = hashlib.sha256()
    with DESTINATION.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    print(f"Complete: {DESTINATION.name} bytes={EXPECTED_BYTES} sha256={digest.hexdigest()}")


if __name__ == "__main__":
    main()
