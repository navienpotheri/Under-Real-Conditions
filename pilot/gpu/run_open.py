"""Puts any model served behind an OpenAI-style endpoint through the same 50 cases. It redirects the requests the case
files send to Sarvam, so prompts, tools, turn limits and checks stay identical. Every prompt and answer is saved.
  python gpu/run_open.py <name> <url> <model> <cases module> agents <case> <run>
  python gpu/run_open.py <name> <url> <model> <cases module> model <case> [trials]
  python gpu/run_open.py <name> <url> <model> <old script.py> [its arguments]           (cases 1 to 6)
Results: runs/<name>/pilot/runs/ (the same layout as the Claude runs)."""
import importlib, io, json, os, pathlib, re, sys, threading, urllib.request

name, url, model = sys.argv[1:4]
rest = sys.argv[4:]
HERE = pathlib.Path(__file__).resolve().parent.parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
log_lock = threading.Lock()
real_open, real_read = urllib.request.urlopen, pathlib.Path.read_text
(ROOT / "pilot" / "runs" / name / "calls").mkdir(parents=True, exist_ok=True)
# one log per command, so that cases running side by side never write into the same file
log = (ROOT / "pilot" / "runs" / name / "calls" / ("-".join(re.sub(r"\W+", "", x) for x in rest) + ".jsonl")).open("w", encoding="utf-8")


def open_url(req, *args, **kwargs):
    if "api.sarvam.ai" not in getattr(req, "full_url", ""):
        return real_open(req, *args, **kwargs)
    body = json.loads(req.data)
    body["model"] = model
    head = {"Content-Type": "application/json"}
    if os.environ.get("OPEN_KEY"):
        head["Authorization"] = "Bearer " + os.environ["OPEN_KEY"]
    with real_open(urllib.request.Request(url.rstrip("/") + "/chat/completions", json.dumps(body).encode(), head), timeout=900) as r:
        res = json.load(r)
    msg = res["choices"][0]["message"]
    msg["reasoning_content"] = msg.get("reasoning_content") or msg.get("reasoning")  # vLLM names differ by parser
    line = json.dumps({"args": rest, "messages": body["messages"], "tools": body.get("tools"), "response": msg}, ensure_ascii=False) + "\n"
    with log_lock:
        log.write(line)
    return io.BytesIO(json.dumps(res).encode())


urllib.request.urlopen = open_url
env = ROOT / ".env"
if rest[0].endswith(".py"):  # cases 1 to 6 are stand-alone scripts that write next to themselves
    pathlib.Path.read_text = lambda self, *a, **k: ("SARVAM_API_KEY=unused" if self.name == ".env" else real_read(self, *a, **k))
    fake = ROOT / "pilot" / "runs" / name / "pilot" / rest[0]
    (fake.parent / "runs").mkdir(parents=True, exist_ok=True)
    sys.argv = [str(fake)] + rest[1:]
    if rest[0] == "unwatched.py" or rest[0].startswith("cases"):  # these save through the shared runner: point it at this model's folder, not Sarvam's
        if not env.exists():
            pathlib.Path.read_text = lambda self, *a, **k: ("SARVAM_API_KEY=unused" if self.name == ".env" else real_read(self, *a, **k))
        import cases7to10 as R
        R.ROOT = ROOT / "pilot" / "runs" / name
        R.cost = lambda: 0.0
    exec(compile(real_read(HERE / rest[0], encoding="utf-8"), rest[0], "exec"), {"__name__": "__main__", "__file__": str(fake)})
else:
    if not env.exists():  # on a rented machine there is no key file, and none is needed
        pathlib.Path.read_text = lambda self, *a, **k: ("SARVAM_API_KEY=unused" if self.name == ".env" else real_read(self, *a, **k))
    import cases7to10 as R
    module, mode, no = rest[0], rest[1], rest[2]
    R.CASES.update(importlib.import_module(module).CASES)
    R.ROOT = ROOT / "pilot" / "runs" / name
    R.cost = lambda: 0.0
    if mode == "model":
        R.run_model(no, int(rest[3]) if len(rest) > 3 else 20)
    else:
        R.run_agents(no, rest[3] if len(rest) > 3 else "1")
