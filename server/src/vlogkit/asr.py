"""Speech-to-text worker (Apple Silicon, mlx-whisper). Standalone on purpose: it runs in its own
environment (``uv run --no-project --with mlx-whisper python asr.py ...``) so the MCP server itself
stays light.

usage: asr.py <workspace dir> <language code|auto> [--out subdir] [clip ids ...]
Reads <workspace>/wav/<id>.wav, writes <workspace>/<out>/<id>.json (whisper segments with word times).
One clip at a time with a capped memory cache: several whisper processes at once exhaust memory.
It may be started while the server's footage_prepare job is still writing the wav files: it takes each
clip once that job has finished it, and ends when the job has ended and nothing is left.
"""
import sys, os, json, glob, time

MODEL = os.environ.get("VLOGKIT_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")


def prep_running(ws):
    """Is the server's footage_prepare job still at work on this folder?"""
    try:
        os.kill(int(open(os.path.join(ws, "logs", "prep.pid")).read().strip()), 0)
        return "PREP DONE" not in open(os.path.join(ws, "logs", "prep.log"), errors="replace").read()
    except (OSError, ValueError):
        return False


def main():
    args = sys.argv[1:]; out = "asr"
    if "--out" in args:
        i = args.index("--out"); out = args[i + 1]; del args[i:i + 2]
    ws, lang, ids = args[0], args[1], args[2:]
    import mlx.core as mx
    try:
        mx.set_cache_limit(1024 ** 3)
    except Exception:
        mx.metal.set_cache_limit(1024 ** 3)
    import mlx_whisper
    os.makedirs(os.path.join(ws, out), exist_ok=True)
    name = lambda f: os.path.splitext(os.path.basename(f))[0]
    t0 = time.time(); n = 0; seen = set(); fresh = time.time()
    while True:
        # asked before listing, so a clip finished just before the job ended is not missed; a job that has
        # prepared nothing for half an hour is taken for dead
        wait = prep_running(ws) and time.time() - fresh < 1800
        found = [f for f in sorted(glob.glob(os.path.join(ws, "wav", "*.wav"))) if not ids or name(f) in ids]
        # while the job runs, a clip's wav is complete once its meta.txt is there (prep writes that last)
        todo = [f for f in found if f not in seen and (not wait or os.path.exists(os.path.join(ws, "ov", name(f), "meta.txt")))]
        if not todo:
            if not wait:
                break
            time.sleep(3); continue
        seen.update(todo); fresh = time.time()
        for p in todo:
            cid = name(p); dst = os.path.join(ws, out, cid + ".json")
            if os.path.exists(dst) and not ids:
                continue
            kw = {} if lang == "auto" else {"language": lang}
            r = mlx_whisper.transcribe(p, path_or_hf_repo=MODEL, word_timestamps=True, temperature=0.0,
                                       condition_on_previous_text=False, verbose=None, **kw)
            json.dump(r, open(dst + ".tmp", "w"), ensure_ascii=False); os.replace(dst + ".tmp", dst); n += 1
            try:
                mx.clear_cache()
            except Exception:
                mx.metal.clear_cache()
            print(f"{cid} lang={r.get('language')} segments={len(r.get('segments', []))} ({n}/{len(found)}, {time.time()-t0:.0f}s)", flush=True)
    print(f"ASR DONE: {n} clips transcribed in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
