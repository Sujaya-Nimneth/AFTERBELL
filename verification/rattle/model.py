"""Check the actual kernel's AnTT specifications and mathematical lemmas.

This separate target does not generate or verify Rattle MIR.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from preflight import ANTT, HERE, UPSTREAM, source_errors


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


if __name__ == "__main__":
    errors = source_errors()
    if errors or not ANTT.is_file():
        sys.exit("\n".join(errors) or "Build the optional AnTT checker first.")
    with TemporaryDirectory() as folder:
        source = prepare(Path(folder))
        sys.exit(
            subprocess.call([ANTT, "check", "--no-cache", "src"], cwd=source.parents[1])
        )
