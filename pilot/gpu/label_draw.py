"""Draw 100 checks for hand labelling: every case at least twice, models balanced, chosen without looking at any verdict."""
import collections, json, random
from grade import MODELS, RUNS, HERE

G = [json.loads(l) for l in (HERE / "out" / "grades.jsonl").open(encoding="utf-8")]
done = {(r["model"], r["case"], r["check"]) for r in json.loads((RUNS / "human-labels.json").read_text(encoding="utf-8"))}
by_case = collections.defaultdict(list)
for g in G:
    if g["case"] not in (5, 31, 36) and g["verdict"] != "missing" and (g["model"], g["case"], g["check"]) not in done:
        by_case[g["case"]].append((g["model"], g["case"], g["check"]))
rng = random.Random(100)
cases = sorted(by_case)
slots = cases * 2 + rng.sample(cases, 100 - 2 * len(cases))
rng.shuffle(slots)
count, used, pick = collections.Counter(), set(), []
for c in slots:
    options = [k for k in by_case[c] if (k[1], k[2]) not in used] or [k for k in by_case[c] if k not in pick]
    fewest = min(count[k[0]] for k in options)
    k = rng.choice(sorted(k for k in options if count[k[0]] == fewest))
    count[k[0]] += 1
    used.add((k[1], k[2]))
    pick.append(k)
pick.sort(key=lambda k: k[1])  # one case's checks side by side, so its story is read once
(RUNS / "label100-key.json").write_text(json.dumps([{"model": m, "case": c, "check": x} for m, c, x in pick], indent=1, ensure_ascii=False), encoding="utf-8")
print(len(pick), "checks,", len({k[1] for k in pick}), "cases,", dict(count))
for i, k in enumerate(pick, 1):
    print(i, k[1], k[2])
