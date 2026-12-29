"""Speech-to-text worker (Apple Silicon, mlx-whisper). Standalone on purpose: it runs in its own
environment (``uv run --no-project --with mlx-whisper python asr.py ...``) so the MCP server itself
stays light.

usage: asr.py <workspace dir> <language code|auto> [--out subdir] [clip ids ...]
Reads <workspace>/wav/<id>.wav, writes <workspace>/<out>/<id>.json (whisper segments with word times).
One clip at a time with a capped memory cache: several whisper processes at once exhaust memory.
"""
import sys, os, json, glob, time

MODEL = os.environ.get("VLOGKIT_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")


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
    files = sorted(glob.glob(os.path.join(ws, "wav", "*.wav")))
    if ids:
        files = [f for f in files if os.path.splitext(os.path.basename(f))[0] in ids]
    t0 = time.time(); n = 0
    for p in files:
        cid = os.path.splitext(os.path.basename(p))[0]; dst = os.path.join(ws, out, cid + ".json")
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
        print(f"{cid} lang={r.get('language')} segments={len(r.get('segments', []))} ({n}/{len(files)}, {time.time()-t0:.0f}s)", flush=True)
    print(f"ASR DONE: {n} clips transcribed in {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
