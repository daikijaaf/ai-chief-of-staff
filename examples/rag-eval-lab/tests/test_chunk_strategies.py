"""Tests for the chunking strategy comparison.

Checks that every strategy produces units tied to paragraphs, that
fixed windows respect their size, that parent-child children stay
inside their parent section, and that the comparison runs end to end
with metrics in range.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_eval_lab.chunk_eval import run_chunk_evaluation
from rag_eval_lab.chunk_strategies import (
    CHILD_CHARS,
    FIXED_CHARS,
    STRATEGIES,
    build_units,
)

ROOT = Path(__file__).resolve().parent.parent


class ChunkStrategiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.units = {
            strategy: build_units(ROOT / "docs", strategy)
            for strategy in STRATEGIES
        }

    def test_unknown_strategy_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_units(ROOT / "docs", "no-such-strategy")

    def test_every_unit_has_paragraphs(self) -> None:
        for strategy, units in self.units.items():
            with self.subTest(strategy=strategy):
                self.assertGreater(len(units), 0)
                for unit in units:
                    self.assertGreaterEqual(len(unit.paragraphs), 1)

    def test_structure_matches_default_chunk_count(self) -> None:
        from rag_eval_lab.chunking import load_corpus

        self.assertEqual(
            len(self.units["structure"]), len(load_corpus(ROOT / "docs"))
        )

    def test_fixed_windows_respect_size(self) -> None:
        for strategy in ("fixed", "fixed_overlap"):
            for unit in self.units[strategy]:
                self.assertLessEqual(len(unit.chunk.text), FIXED_CHARS)

    def test_parent_child_children_stay_small(self) -> None:
        for unit in self.units["parent_child"]:
            self.assertLessEqual(len(unit.chunk.text), CHILD_CHARS)
        self.assertGreater(
            len(self.units["parent_child"]), len(self.units["structure"])
        )

    def test_evaluation_runs_with_metrics_in_range(self) -> None:
        results = run_chunk_evaluation(ROOT)
        self.assertEqual(set(results), set(STRATEGIES))
        for entry in results.values():
            for mode_entry in entry["modes"].values():
                self.assertGreaterEqual(mode_entry["recall_at_5"], 0.0)
                self.assertLessEqual(mode_entry["recall_at_5"], 1.0)
                self.assertGreaterEqual(mode_entry["mrr"], 0.0)
                self.assertLessEqual(mode_entry["mrr"], 1.0)
                self.assertEqual(len(mode_entry["per_question"]), 41)


if __name__ == "__main__":
    unittest.main()
