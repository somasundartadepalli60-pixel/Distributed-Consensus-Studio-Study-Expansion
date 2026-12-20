"""Validate the reproducible, complete benchmark manifest instead of emitting duplicate Python."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio_shared.test_loader import verify_manifest
if __name__ == '__main__':
    print(f"{verify_manifest(ROOT / 'tests' / 'consolidated_cases.json')} compact regression scenarios verified")
