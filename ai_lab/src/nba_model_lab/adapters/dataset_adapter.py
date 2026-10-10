"""Read-only dataset adapter for loading versioned research datasets (JSON / JSONL)."""
import json
from pathlib import Path
from typing import Any, Optional

from nba_model_lab.contracts import PlayerFeatureVectorDTO


class DatasetAdapter:
    """Reads versioned, provenance-tracked NBA training datasets without database access."""

    SCHEMA_VERSION = "1.0.0"

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.data_dir = data_dir or Path(__file__).resolve().parent.parent.parent.parent / "datasets"

    def load_feature_vectors(self, dataset_filename: str) -> list[PlayerFeatureVectorDTO]:
        """Load PlayerFeatureVectorDTO records from a JSON / JSONL file.

        Preserves None for missing data; does not fabricate zeroes or arbitrary averages.
        """
        filepath = self.data_dir / dataset_filename
        if not filepath.exists():
            return []

        results: list[PlayerFeatureVectorDTO] = []
        if filepath.suffix == ".jsonl":
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        data = json.loads(line)
                        results.append(PlayerFeatureVectorDTO.model_validate(data))
        else:
            with open(filepath, "r", encoding="utf-8") as f:
                content = json.load(f)
                items = content.get("records", content) if isinstance(content, dict) else content
                for item in items:
                    results.append(PlayerFeatureVectorDTO.model_validate(item))
        return results

    def save_feature_vectors(
        self,
        records: list[PlayerFeatureVectorDTO],
        dataset_filename: str,
        provenance: str = "exported_stats",
    ) -> Path:
        """Write records to versioned research dataset with provenance metadata."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        filepath = self.data_dir / dataset_filename

        metadata = {
            "schema_version": self.SCHEMA_VERSION,
            "provenance": provenance,
            "record_count": len(records),
            "records": [r.model_dump() for r in records],
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        return filepath
