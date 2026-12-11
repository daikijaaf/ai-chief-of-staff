"""Command line entry point for user-spend-model-lab (v2).

Usage:
    python -m spend_lab model     compute the coefficient model, write
                                  output/model_v2.json, the summary and
                                  the xlsx workbook
    python -m spend_lab verify    independently recompute and compare
                                  (writes output/verification.json)
    python -m spend_lab evaluate  classify the gold set to leaves and
                                  report accuracy (output/evaluation.json)
    python -m spend_lab explorer  generate site/explorer.html
    python -m spend_lab docs      regenerate docs/generated/
    python -m spend_lab all       model + verify + evaluate + explorer + docs

No API key is needed. Standard library only, except the xlsx workbook
(openpyxl), which is passed through LibreOffice headless conversion
when available so the file carries shared strings and cached values.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from spend_lab import classify, evaluate, explorer, model, verify  # noqa: E402

DATA = PROJECT_ROOT / "data"
OUTPUT = PROJECT_ROOT / "output"


def _libreoffice_roundtrip(xlsx_path):
    """Re-save through LibreOffice via a temp directory.

    Converting into the same directory as the source silently fails at
    store time (LibreOffice cannot overwrite the file it opened), while
    still exiting 0, so the converted file is produced in a temp dir
    and moved over the original. The point of the round trip is that
    the delivered file carries shared strings instead of openpyxl's
    inline strings, which Excel for the web refuses to save.
    """
    import shutil
    import tempfile
    try:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["soffice", "--headless", "--calc", "--convert-to", "xlsx", "--outdir", tmp, str(xlsx_path)],
                check=True, capture_output=True, timeout=180,
            )
            converted = Path(tmp) / xlsx_path.name
            if converted.exists():
                shutil.move(str(converted), str(xlsx_path))
    except Exception as exc:  # noqa: BLE001 - conversion is best effort
        print(f"libreoffice roundtrip skipped: {exc}", file=sys.stderr)


def cmd_model(_args):
    built = model.build_model(DATA, OUTPUT)
    anchors, hierarchy, coefficients = model.load_inputs(DATA)
    model.write_summary(built, hierarchy, anchors, OUTPUT / "model_summary.md")
    verification = None
    vpath = OUTPUT / "verification.json"
    if vpath.exists():
        import json
        with open(vpath, encoding="utf-8") as fh:
            verification = json.load(fh)
    evaluation = evaluate.run(DATA / "gold.json", hierarchy, classify.classify_record)
    from spend_lab import workbook
    xlsx_path = OUTPUT / "spend_model.xlsx"
    workbook.build(built, hierarchy, anchors, coefficients, verification, evaluation, xlsx_path)
    _libreoffice_roundtrip(xlsx_path)
    t = built["totals"]
    print(f"leaves={len(built['leaves'])} total2={t['amount_2plus_yen']} total_single={t['amount_single_yen']}")
    return built


def cmd_verify(_args):
    result = verify.run(DATA, OUTPUT)
    print(f"verification={result['display']} all_matched={result['all_matched']}")
    return result


def cmd_evaluate(_args):
    hierarchy = classify.load_hierarchy(DATA / "hierarchy.json")
    results = evaluate.run(DATA / "gold.json", hierarchy, classify.classify_record, OUTPUT / "evaluation.json")
    print(f"gold={results['gold_size']} item_accuracy={results['item_accuracy']} leaf_accuracy={results['leaf_accuracy']}")
    return results


def cmd_explorer(_args):
    path = explorer.build(DATA, OUTPUT, PROJECT_ROOT / "site")
    print(f"explorer={path}")
    return {"explorer": str(path)}


def cmd_docs(_args):
    import generate_docs
    written = generate_docs.generate()
    print("docs=" + ",".join(written))
    return {"docs": written}


COMMANDS = {"model": cmd_model, "verify": cmd_verify, "evaluate": cmd_evaluate, "explorer": cmd_explorer, "docs": cmd_docs}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] == "all":
        cmd_model([])
        cmd_verify([])
        cmd_model([])  # rebuild the workbook now that verification exists
        cmd_evaluate([])
        cmd_explorer([])
        cmd_docs([])
        return 0
    command = argv[0]
    if command not in COMMANDS:
        print(__doc__)
        return 2
    COMMANDS[command](argv[1:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
