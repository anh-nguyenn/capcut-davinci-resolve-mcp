"""Command line access to the pipeline steps, for use without the MCP server:

    vlogkit <footage folder> <step> [arguments]

steps: project prep transcript sheets music looks sfx gfx audio verify resolve capcut beats, or `compile <edit.py>`.
Each step prints its own usage when called without arguments. `vlogkit check` (no folder) reports what is
installed and what is missing. Transcription has no command: it runs through the MCP tool.
"""
import os, sys, runpy, subprocess

STEPS = ("project", "prep", "transcript", "sheets", "music", "looks", "sfx", "gfx", "audio", "verify", "resolve", "capcut", "beats")


def main():
    a = sys.argv[1:]
    if a[:1] == ["check"]:
        from . import check
        sys.exit(check.main())
    if len(a) < 2:
        raise SystemExit(__doc__)
    folder, step, rest = os.path.abspath(a[0]), a[1], a[2:]
    os.environ["VLOGKIT_PROJECT"] = folder
    if step == "project":
        from . import project
        return project.main([folder] + rest)
    if step == "compile":
        script = rest[0] if rest else os.path.join(folder, "edit assets", "edit.py")
        sys.exit(subprocess.run([sys.executable, script], cwd=folder).returncode)
    if step not in STEPS:
        raise SystemExit(__doc__)
    sys.argv = [step] + rest
    runpy.run_module("vlogkit." + step, run_name="__main__")


if __name__ == "__main__":
    main()
