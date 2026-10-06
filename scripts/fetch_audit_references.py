"""Explicit, bounded reference refresh; ordinary historical audits are offline."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
SEASONS = ("1950-51", "1956-57", "1973-74", "1995-96", "2015-16", "2022-23")
SOURCES = {season: f"https://www.nba.com/news/history-season-review-{season}" for season in SEASONS}
SOURCES["george-mikan"] = "https://www.nba.com/lakers/history/alumni/george-mikan"
SOURCES["kings-2024-25"] = "https://cdn.nba.com/teams/uploads/sites/1610612758/2025/01/2024-25-Sacramento-Kings-Media-Guide.pdf"


def main():
    destination = ROOT / "nba_bot/data/staging/audit_references"
    destination.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for key, url in SOURCES.items():
        extension = ".pdf" if url.endswith(".pdf") else ".html"
        path = destination / (key + extension)
        try:
            if not path.exists():
                response = requests.get(url, timeout=(10, 30))
                response.raise_for_status()
                content = response.content
                if extension == ".pdf" and not content.startswith(b"%PDF"):
                    raise ValueError("not a PDF response")
                if extension == ".html" and key not in response.text:
                    raise ValueError("reference page identity absent")
                path.write_bytes(content)
            content = path.read_bytes()
            manifest[key] = {"url": url, "path": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content),
                "observed_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}
            print(key, "saved", len(content), flush=True)
        except Exception as exc:
            manifest[key] = {"url": url, "status": "insufficient_data", "error": type(exc).__name__}
            print(key, type(exc).__name__, flush=True)
    (ROOT / "docs/historical_reference_sources.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
