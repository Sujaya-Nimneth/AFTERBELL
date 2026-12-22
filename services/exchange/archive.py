"""Content-addressed local sessions. Imports are re-executed, never deserialized as objects."""

import base64
import hashlib
import json
import os
import re
import stat
from collections import OrderedDict
from dataclasses import replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from checkpoint import Checkpoint, canonical, digest
from replay import Recipe, Recording

TRANSFER_LIMIT = 6 * 1024 * 1024
LIBRARY_LIMIT = 512 * 1024 * 1024
DISK_LIMIT = 32 * 1024 * 1024
FOLDER = Path(__file__).resolve().parents[2] / ".afterbell" / "v1"


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate fields")
    return result


def manifest(run):
    return {
        "recipe": run.recipe.model_dump(),
        "journal": run.log,
        "hashes": {str(t): p.sha for t, p in run.points.items()},
    }


def export(run):
    doc = manifest(run)
    data = canonical({"version": 1, "recording": doc, "digest": digest(doc)})
    if len(data) > TRANSFER_LIMIT:
        raise ValueError("Session exceeds transfer limit")
    return data


def imported(raw, progress=None):
    if len(raw) > TRANSFER_LIMIT:
        raise ValueError("Oversized recording")
    try:
        data = json.loads(raw, object_pairs_hook=unique)
        doc = data["recording"]
        if (
            type(data["version"]) is not int
            or data["version"] != 1
            or data["digest"] != digest(doc)
        ):
            raise ValueError("Invalid recording")
        recipe = Recipe.model_validate(doc["recipe"])
        run = Recording.record(recipe, progress)
        if export(run) != canonical(data):
            raise ValueError("Journal or state mismatch")
        return run
    except (KeyError, ValueError, TypeError, RecursionError, OverflowError) as e:
        raise ValueError("Corrupt or incompatible recording") from e


def label(run):
    r = run.recipe
    return f"{r.config.preset} · seed {r.config.seed} · " + (
        f"{r.fork.change} at {r.fork.tick}s" if r.fork else "baseline"
    )


def stamp(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Recording must be a regular file")
    return info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


class Library:
    def __init__(self, path=FOLDER):
        self.path = path
        self.cache = OrderedDict()
        self.lock = Lock()

    def remember(self, key, run):
        self.cache[key] = (stamp(self.path / (key + ".json")), run)
        self.cache.move_to_end(key)
        if len(self.cache) > 4:
            self.cache.popitem(last=False)

    def save(self, run, parent=None):
        doc = manifest(run)
        doc["_label"] = label(run)
        doc["parent"] = parent
        doc["points"] = {
            str(t): base64.b64encode(p.data).decode() for t, p in run.points.items()
        }
        pool = {}
        doc["streams"] = {
            str(t): [
                [name, pool.setdefault(words, len(pool))] for name, words in p.streams
            ]
            for t, p in sorted(run.points.items())
        }
        doc["words"] = list(pool)
        data = canonical(doc)
        if len(data) > DISK_LIMIT:
            raise ValueError("Recording exceeds local size limit")
        key = hashlib.sha256(data).hexdigest()
        with self.lock:
            self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
            target = self.path / (key + ".json")
            if target.is_symlink():
                raise ValueError("Refusing a linked recording")
            if target.exists():
                if stamp(target)[1] != len(data) or target.read_bytes() != data:
                    raise ValueError(
                        "Existing recording is damaged. Move it aside before retrying."
                    )
            else:
                used = sum(p.lstat().st_size for p in self.path.glob("*.json"))
                if used + len(data) > LIBRARY_LIMIT:
                    raise ValueError(
                        "Replay library full. Move saved runs to a backup folder and retry."
                    )
                with NamedTemporaryFile(dir=self.path, delete=False) as f:
                    temporary = Path(f.name)
                    try:
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())
                        os.link(temporary, target)
                    finally:
                        temporary.unlink(missing_ok=True)
            self.remember(key, replace(run, parent=parent))
        return key

    def get(self, key):
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise ValueError("Unknown recording")
        with self.lock:
            try:
                path = self.path / (key + ".json")
                current = stamp(path)
                if key in self.cache:
                    saved, run = self.cache[key]
                    if saved == current:
                        self.cache.move_to_end(key)
                        return run
                    del self.cache[key]
                with path.open("rb") as f:
                    data = f.read(DISK_LIMIT + 1)
                if len(data) > DISK_LIMIT or hashlib.sha256(data).hexdigest() != key:
                    raise ValueError("Damaged recording")
                doc = json.loads(data, object_pairs_hook=unique)
                recipe = Recipe.model_validate(doc["recipe"])
                points = {
                    int(t): Checkpoint(
                        int(t),
                        doc["hashes"][t],
                        base64.b64decode(raw, validate=True),
                        tuple(
                            (name, doc["words"][i])
                            for name, i in doc.get("streams", {}).get(t, [])
                        ),
                    )
                    for t, raw in doc["points"].items()
                }
                run = Recording(recipe, points, doc["journal"], doc.get("parent"))
                run.seek(run.end)
            except (
                OSError,
                KeyError,
                IndexError,
                ValueError,
                TypeError,
                RecursionError,
                AttributeError,
                RuntimeError,
                OverflowError,
            ) as e:
                raise ValueError("Missing, corrupt or incompatible recording") from e
            self.remember(key, run)
            return run

    def recent(self):
        paths = sorted(
            (p for p in self.path.glob("*.json") if not p.is_symlink() and p.is_file()),
            key=lambda p: p.stat().st_mtime_ns,
            reverse=True,
        )
        return [p.stem for p in paths[:40] if re.fullmatch("[a-f0-9]{64}", p.stem)]

    def catalog(self):
        # The canonical first field is a short, server-generated label.
        # Read only the prefix, without loading every archive into the cache.
        items = []
        for key in self.recent():
            name = "Recording"
            try:
                with (self.path / (key + ".json")).open("rb") as f:
                    head = f.read(256).decode()
                if head.startswith('{"_label":'):
                    name, _ = json.JSONDecoder().raw_decode(head[len('{"_label":') :])
                    if not isinstance(name, str):
                        name = "Unknown"
            except (OSError, ValueError):
                name = "Unreadable"
            items.append({"id": key, "label": name})
        return items
