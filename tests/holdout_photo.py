"""Prepare a private, disposable demo for the optional browser recall test."""
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys


def prepare(source, dest, label):
    if dest.parent != Path("tmp").resolve() or any(dest.iterdir()):
        raise ValueError("Expected a fresh test directory under tmp")
    with sqlite3.connect((source / "flow.db").as_uri() + "?mode=ro", uri=True) as src:
        rows = src.execute("SELECT id, meta, vec FROM photos ORDER BY rowid").fetchall()
    held_out, = (key for key, meta, _ in rows if any(
        obj["label"] == label for obj in json.loads(meta)["features"]["objects"]
    ))
    with sqlite3.connect(dest / "flow.db") as target:
        target.execute("CREATE TABLE photos(id TEXT PRIMARY KEY, meta TEXT, vec TEXT)")
        for key, meta, vec in rows:
            if not re.fullmatch("[a-f0-9]{64}", key) or not json.loads(vec):
                raise ValueError("Invalid demo index")
            if key == held_out:
                continue
            for suffix in ("", ".jpg", "-sm.jpg"):
                shutil.copyfile(source / (key + suffix), dest / (key + suffix))
            target.execute("INSERT INTO photos VALUES(?,?,?)", (key, meta, vec))
    return dict(id=held_out, count=len(rows))


def verify(directory, count, key):
    with sqlite3.connect((directory / "flow.db").as_uri() + "?mode=ro", uri=True) as db:
        sizes = dict(db.execute("SELECT id, json_array_length(vec) FROM photos"))
    if key not in sizes or len(sizes) != count or not all(sizes.values()):
        raise AssertionError("Photo missing from stored search vectors")


if __name__ == "__main__":
    if sys.argv[1] == "--verify":
        verify(Path(sys.argv[2]).resolve(), int(sys.argv[3]), sys.argv[4])
    else:
        print(json.dumps(prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3])))
