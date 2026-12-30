"""Refresh or check the five embedded results in the local design preview."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from evaluation.run import BASE, compare, mutate

PAGE = Path(__file__).with_name("preview.html")
CASES = ("replace", "assumption", "side", "strengthen_true", "unchanged")


def replay():
    records = {}
    with tempfile.TemporaryDirectory() as folder:
        for name in CASES:
            project = Path(folder) / name
            shutil.copytree(BASE, project)
            mutate(project, name)
            report, code = compare(BASE, project, True)
            records[name] = {"exit": code, **report}
    return json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2).replace("<", "\\u003c")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    source = PAGE.read_text(encoding="utf8")
    marker = '<script id="records" type="application/json">'
    start = source.index(marker) + len(marker)
    end = source.index("</script>", start)
    updated = source[:start] + "\n" + replay() + "\n" + source[end:]
    if args.write:
        PAGE.write_text(updated, encoding="utf8", newline="\n")
    elif source != updated:
        sys.exit("Preview differs from the revision checker. Inspect changes before using --write.")
    print("Verified", len(CASES), "revision records")
