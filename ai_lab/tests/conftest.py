"""Test fixtures and path configuration for ai_lab tests."""
import sys
from pathlib import Path

# Add src to sys.path so tests can import nba_model_lab directly
SRC_PATH = Path(__file__).resolve().parent.parent / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))
