"""Runs all 50 cases on one served model: eight-agent runs, and the single-model questions. Safe to restart: finished parts are skipped.
  python gpu/run_all.py <name> <url> <model> [--parallel 8] [--only 1,7,36]
<name> is the results folder the grader reads: glm, gptoss, gemma or sarvam_open."""
import argparse, concurrent.futures, pathlib, subprocess, sys, time

PILOT = pathlib.Path(__file__).resolve().parent.parent
MODULES = {range(7, 11): "cases7to10", range(11, 21): "cases11to20", range(21, 31): "cases21to30",
           range(32, 41): "cases31to40", range(41, 51): "cases41to50"}


def commands():
    """(case, arguments for run_open.py, the file that shows the part has finished)"""
    early = [(1, ["mh01.py", "b1"], "final-b1"), (2, ["mh02b.py", "1"], "mh02b-1"), (3, ["mh03b.py", "1"], "mh03b-1"),
             (3, ["mh03b_pairs.py"], "mh03b-pairs"), (4, ["mh04.py", "1"], "mh04-1"), (5, ["mh05.py", "1"], "mh05-1"),
             (6, ["mh06.py", "1"], "mh06-1")]
    out = early + [(31, ["unwatched.py", "agents", v, "1"], f"mh00-{v}-1") for v in ("reviewed", "unchecked")]
    out += [(31, ["unwatched.py", "model"], "uw-model")]
    for cases, module in MODULES.items():
        for case in cases:
            run = "flat-1" if case == 36 else "1"
            args = ["cases31to40.py", "agents", "36", "1", "flat"] if case == 36 else [module, "agents", str(case), run]
            out.append((case, args, f"mh{case:02d}-{run}"))
            out.append((case, [module, "model", str(case)], f"mh{case:02d}-model"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("url")
    ap.add_argument("model")
    ap.add_argument("--parallel", type=int, default=8)
    ap.add_argument("--only")
    a = ap.parse_args()
    results = PILOT / "runs" / a.name / "pilot" / "runs"
    logs = PILOT / "runs" / a.name / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in a.only.split(",")} if a.only else None
    todo = [c for c in commands() if (only is None or c[0] in only) and not (logs / f"{c[2]}.done").exists()]
    print(len(todo), "parts to run", flush=True)

    def one(part):
        case, args, folder = part
        start = time.time()
        with (logs / f"{folder}.txt").open("w", encoding="utf-8") as out:
            code = subprocess.run([sys.executable, "-X", "utf8", str(PILOT / "gpu" / "run_open.py"), a.name, a.url, a.model] + args,
                                  cwd=PILOT, stdout=out, stderr=subprocess.STDOUT).returncode
        if code == 0:
            (logs / f"{folder}.done").write_text("")
        print(f"case {case:2} {folder:18} {'ok' if code == 0 else 'FAILED'} {time.time() - start:.0f}s", flush=True)
        return code == 0

    with concurrent.futures.ThreadPoolExecutor(a.parallel) as pool:
        done = list(pool.map(one, todo))
    print(sum(done), "of", len(done), "parts finished; results in", results)
    sys.exit(0 if all(done) else 1)


if __name__ == "__main__":
    main()
