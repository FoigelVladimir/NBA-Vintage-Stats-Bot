"""Resume-download the pinned public player game source into ignored staging."""
from pathlib import Path
import hashlib
import requests


VERSION = 515
EXPECTED_BYTES = 389_667_759
URL = "https://www.kaggle.com/api/v1/datasets/download/eoinamoore/historical-nba-data-and-player-box-scores"
DESTINATION = Path(__file__).resolve().parents[1] / "nba_bot/data/staging/eoinamoore-v515-PlayerStatistics.csv"


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    current = DESTINATION.stat().st_size if DESTINATION.exists() else 0
    if current > EXPECTED_BYTES:
        raise ValueError("Staging file exceeds published size")
    if current < EXPECTED_BYTES:
        with requests.get(
            URL, params={"filename": "PlayerStatistics.csv", "datasetVersionNumber": VERSION},
            headers={"Range": f"bytes={current}-{EXPECTED_BYTES - 1}"},
            stream=True, timeout=(30, 90),
        ) as response:
            response.raise_for_status()
            expected = f"bytes {current}-{EXPECTED_BYTES - 1}/{EXPECTED_BYTES}"
            if response.status_code != 206 or response.headers.get("Content-Range") != expected:
                raise ValueError("Unexpected source byte range")
            with DESTINATION.open("ab") as output:
                next_progress = current + 64 * 1024 * 1024
                for block in response.iter_content(chunk_size=4 * 1024 * 1024):
                    if block:
                        output.write(block)
                        current += len(block)
                        if current >= next_progress:
                            print(f"Downloaded {current}/{EXPECTED_BYTES} bytes", flush=True)
                            next_progress += 64 * 1024 * 1024
    if DESTINATION.stat().st_size != EXPECTED_BYTES:
        raise ValueError("Download incomplete")
    digest = hashlib.sha256()
    with DESTINATION.open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            digest.update(block)
    print(f"Complete: {DESTINATION.name} sha256={digest.hexdigest()}")


if __name__ == "__main__":
    main()
