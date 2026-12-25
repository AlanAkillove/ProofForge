"""Route by catalog, then compare the selected skill with a fresh baseline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import time

from . import transfer as t
from .runner import request, encode


def select(row):
    try:
        name = t.answer(row)
        if isinstance(name, str) and name in [*t.catalog(), "none"]:
            return name
    except (ValueError, TypeError, RecursionError):
        pass
    return "invalid"


def plan():
    questions = {k:c["prompt"] for k,c in t.CASES.items()}
    questions.update({f"N{i}":q for i,q in enumerate(t.CONTROLS,1)})
    return {key:t.route_prompt(q) for key,q in questions.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--out", type=Path, default=t.ROOT.parent / "proofforge-runs")
    args = parser.parse_args()
    routes = plan()
    settings = dict(model="deepseek-flash", thinking={"type":"enabled"},
                    response_format={"type":"json_object"}, max_tokens=4096)
    if not args.live:
        print(f"{len(routes)} routing and {2*len(t.CASES)} task requests planned. Offline.")
        return
    if args.max_calls < 1 or not os.getenv("DEEPSEEK_API_KEY"):
        parser.error("Supply a positive request cap and DEEPSEEK_API_KEY")
    source = hashlib.sha256()
    for path in [Path(__file__), Path(t.__file__), *sorted((t.ROOT/"experiments/fixtures/rc2").glob("*/SKILL.md.txt"))]:
        source.update(path.read_bytes())
    source.update(encode(settings))
    folder = args.out / ("transfer-"+source.hexdigest()[:16])
    folder.mkdir(exist_ok=True, parents=True)
    print(folder)
    calls = 0

    def run(item):
        name, messages = item
        path = folder / (name+".json")
        payload = dict(settings, messages=messages)
        start = time.monotonic()
        response = request(payload)
        data = dict(response, payload=payload, elapsed_s=round(time.monotonic()-start,3))
        temp = path.with_suffix(".tmp")
        temp.write_bytes(encode(data))
        temp.replace(path)

    def batch(jobs):
        nonlocal calls
        pending = [(name,prompt) for name,prompt in jobs.items() if not (folder/(name+".json")).exists()]
        random.Random(42).shuffle(pending)
        with ThreadPoolExecutor(max_workers=6) as pool:
            while pending and calls < args.max_calls:
                n = min(len(pending), 6, args.max_calls-calls)
                calls += n
                list(pool.map(run, pending[:n]))
                del pending[:n]
                print(f"{calls} new requests", flush=True)
        return not pending

    if not batch(routes):
        return
    tasks = {}
    for key, case in t.CASES.items():
        chosen = select(json.loads((folder/(key+".json")).read_bytes()))
        for arm in ["baseline","selected"]:
            name = chosen if arm=="selected" and chosen!="invalid" else "none"
            tasks[key+"-"+arm] = t.task_prompt(case,name)
    batch(tasks)


if __name__ == "__main__":
    main()
