"""Command line access to the pipeline steps, for use without the MCP server:

    vlogkit <footage folder> <step> [arguments]

steps: project prep transcript sheets music looks sfx gfx audio verify resolve capcut beats beauty, or `compile <edit.py>`.
A step that needs arguments prints its usage when called without them. `vlogkit check` (no folder) reports what is
installed and what is missing. Transcription has no command: it runs through the MCP tool. The beauty step needs
OpenCV added to the environment: uv run --project server --with opencv-python-headless vlogkit <folder> beauty make
"""
import os, sys, runpy, subprocess

STEPS = ("project", "prep", "transcript", "sheets", "music", "looks", "sfx", "gfx", "audio", "verify", "resolve", "capcut", "beats", "beauty")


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
        script = os.path.join(folder, "edit assets", "edit.py")
        if rest:                                # found from where the command was typed, else inside the footage folder:
            script = os.path.abspath(rest[0])   # it runs with that folder as its working directory, so it is made absolute
            if not os.path.exists(script):
                script = os.path.join(folder, rest[0])
        sys.exit(subprocess.run([sys.executable, script], cwd=folder).returncode)
    if step not in STEPS:
        raise SystemExit(__doc__)
    sys.argv = [step] + rest
    runpy.run_module("vlogkit." + step, run_name="__main__")


if __name__ == "__main__":
    main()
