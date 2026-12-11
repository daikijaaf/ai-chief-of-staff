"""Build generated artifacts the tests need, if they are absent.

data/hierarchy.json and output/model_v2.json are generated files and are
not shipped in this copy of the lab (size). A clean checkout therefore
builds them once, deterministically, before any test reads them.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def ensure_artifacts():
    if not (ROOT / "data" / "hierarchy.json").exists():
        import build_taxonomy

        build_taxonomy.build()
    if not (ROOT / "output" / "model_v2.json").exists():
        from spend_lab import model

        model.build_model()


ensure_artifacts()
