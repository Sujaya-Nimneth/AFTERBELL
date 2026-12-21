"""Check the actual kernel's AnTT specifications and mathematical lemmas.

This separate target does not generate or verify Rattle MIR.
"""

import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import digest, reject_shortcuts, report, save
from .preflight import ANTT, HERE, UPSTREAM, sha256, source_errors
from .runner import mutate, run


def project(folder, name, file, **dependencies):
    library = UPSTREAM / "antt/lib"
    mounts = {"std": str(library), "native": str(library / "native"), **dependencies}
    (folder / "src").mkdir(parents=True)
    (folder / "antt-project.json").write_text(
        json.dumps(
            {
                "name": name,
                "mounts": mounts,
                "native-extensions": ["nat"],
            }
        )
    )
    path = folder / "src/Lib.antt"
    shutil.copyfile(HERE / "kernel" / file, path)
    return path


def prepare(work):
    project(work / "specs", "specs", "specs/Lib.antt")
    return project(
        work / "laws", "laws", "proofs/Laws.antt", **{"Rattle.hbr.specs": "../specs"}
    )


def main():
    os.umask(0o077)
    data = report("model")
    errors = source_errors()
    if errors or not ANTT.is_file():
        data["blocker"] = errors or ["Build the optional AnTT checker first."]
        save(data)
        print(data["blocker"])
        return 2
    data["checkerSha256"] = sha256(ANTT)
    save(data)
    command = [ANTT, "check", "--no-cache", "src"]
    with TemporaryDirectory() as folder:
        work = Path(folder)
        source = prepare(work)
        reject_shortcuts(work.rglob("*.antt"))
        good, log = run(command, source.parents[1], "laws", 240)
        data["targets"]["laws"] = good
        good["command"][0] = "$RATTLE_HOME/antt/target/release/antt"
        if good["exit"] == 0 and "0 rejected, 0 with holes" in log:
            good["outcome"] = "Passed"
        save(data)
        if good["outcome"] != "Passed":
            return 1
        mutate(source, "f * l, f, f * p, f)", "f * l, requested, f * p, f)")
        bad, log = run(command, source.parents[1], "laws-negative", 240)
        data["targets"]["mutation"] = bad
        bad["command"][0] = good["command"][0]
        if (
            bad["exit"] == 1
            and "TypeMismatch: in `buyer_credit`" in log
            and "Path ℕ requested f" in log
            and "NoProofFound: in `c3`" in log
            and "2 rejected, 0 with holes" in log
        ):
            bad["outcome"] = "Passed"
        if digest("model") != data["sourceDigest"]:
            raise RuntimeError("Sources changed during verification")
        save(data)
        return 0 if bad["outcome"] == "Passed" else 1


if __name__ == "__main__":
    sys.exit(main())
