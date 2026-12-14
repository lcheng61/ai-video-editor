"""Persistent metadata and content-addressed measurement cache."""

import json
import sqlite3
import zlib
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from catalog import DJI, PACK, baseline, describe_lut

from . import CACHE
from .core import REC, VERSION, Table, dump, grid
from .fingerprint import fingerprint

PINNED = json.loads(Path(__file__).with_name("verified.json").read_text())
ARCHIVE = "https://github.com/shisongsong/lut-studio"
ART = ("creative", "generated", "combined", "adapted")


def metadata(path):
    path = Path(path).resolve()
    item = describe_lut(path)
    digest = item["sha256"]
    pinned = PINNED.get(digest, {})
    name = pinned.get("name", path.stem)
    category = item["role"]
    source = item["source"]
    author, url = "unknown", item.get("source_url")
    derive = redistribute = None
    notes = {}
    recipe = path.with_suffix(".recipe.json")
    if pinned.get("pack") == "archive":
        author, url, derive, redistribute = "shisongsong", ARCHIVE, True, True
        category = "creative"
        item.update(
            input=REC, role="creative", source=ARCHIVE, license="MIT", version="cd8bcc9"
        )
    elif pinned.get("pack") == "codebater":
        author, url, derive, redistribute = "Codebater", PACK, True, True
        with path.open() as stream:
            notes["description"] = stream.readlines(500)[1].strip("# \n")
    elif source == DJI and url:
        author = "DJI"
    elif source == "Local designer" and recipe.is_file():
        author, derive, redistribute = "Local user", True, True
        category = "generated"
        notes = json.loads(recipe.read_text())
    elif source == PACK or source == "unknown":
        category = "unknown"
    rights = path.with_suffix(".rights.json")
    if rights.exists() and not pinned and not url:
        data = json.loads(rights.read_text())
        if data["sha256"] != digest:
            raise ValueError("Stale rights record")
        author, url = data["author"], data["url"]
        derive, redistribute = data["derivatives"], data["redistribution"]
        notes = data.get("notes", {})
        if item["source"] == "Adaptive LUT":
            category = "adapted"
    if (
        not isinstance(notes, dict)
        or not isinstance(notes.get("tags", []), list)
        or not all(isinstance(t, str) for t in notes.get("tags", []))
    ):
        raise ValueError("Invalid notes or tags")
    mode = item.get("input")
    if category == "unknown":
        mode = None
    return dict(
        item,
        id=digest,
        category=category,
        name=name,
        author=author,
        url=url,
        redistribution=redistribute,
        derivatives=derive,
        input_gamut={REC: "BT.709", "D-Log": "D-Gamut", "D-Log 2": "D-Gamut 2"}.get(
            mode
        ),
        input_transfer="display gamma 2.4" if mode == REC else mode,
        output=REC if mode else None,
        output_gamut="BT.709" if mode else None,
        output_transfer="display gamma 2.4" if mode else None,
        input=mode,
        profiles=item.get(
            "compatible_models", [item["model"]] if item["model"] else []
        ),
        tags=notes.get("tags", name.lower().replace("_", "-").split("-")),
        notes=notes,
        interpolation="tetrahedral",
    )


def connection():
    CACHE.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(CACHE / "registry.sqlite", timeout=60)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS library(id TEXT PRIMARY KEY, imported TEXT, metadata TEXT, fingerprint TEXT);
    CREATE TABLE IF NOT EXISTS fingerprints(key TEXT PRIMARY KEY, body BLOB);
    CREATE TABLE IF NOT EXISTS locations(path TEXT PRIMARY KEY, id TEXT);
    """)
    return db


def measure(db, t, m, ref=None):
    key = json.dumps(
        [
            VERSION,
            t.digest,
            t.method,
            ref.digest if ref else None,
            m["input"],
            m["output"],
            m["notes"],
        ],
        sort_keys=True,
    )
    hit = db.execute("SELECT body FROM fingerprints WHERE key=?", (key,)).fetchone()
    if hit:
        fp = json.loads(zlib.decompress(hit[0]))
    else:
        fp = fingerprint(t, m, ref)
        payload = json.dumps(fp, allow_nan=False, default=lambda v: v.tolist()).encode()
        db.execute(
            "INSERT OR REPLACE INTO fingerprints VALUES (?,?)",
            (key, zlib.compress(payload)),
        )
    m.update(
        domain=[t.lo.tolist(), t.hi.tolist()],
        validation="passed" if fp["quality"]["interpolation"]["passed"] else "failed",
    )
    db.execute(
        """INSERT INTO library VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET
               metadata=excluded.metadata,fingerprint=excluded.fingerprint""",
        (t.digest, datetime.now(UTC).isoformat(), json.dumps(m), key),
    )
    db.execute("INSERT OR REPLACE INTO locations VALUES(?,?)", (m["path"], t.digest))
    db.commit()
    return fp


def scan(roots):
    entries, errors = {}, {}
    for root in roots:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if {".venv", ".git", ".cache"}.intersection(p.relative_to(root).parts):
                continue
            if p.suffix.lower() != ".cube" or p.is_symlink() or not p.is_file():
                continue
            try:
                m = metadata(p)
                entries[m["path"]] = m
            except (OSError, TypeError, KeyError, IndexError, ValueError) as e:
                errors[str(p)] = str(e)
    return entries, errors


def reference(items, meta):
    if meta["role"] == "combined" and meta["input"] != REC:
        candidate = baseline(items, meta["model"], meta["input"])
        if candidate and candidate["role"] == "technical":
            return Table(candidate["path"], expected=candidate["id"]).require_unit()
    return None


def index(roots, folder):
    items, errors = scan(roots)
    rows, groups = {}, {}
    with connection() as db:
        for path, m in items.items():
            digest = m["id"]
            if digest in rows:
                rows[digest]["paths"].append(path)
                db.execute(
                    "INSERT OR REPLACE INTO locations VALUES(?,?)", (path, digest)
                )
                continue
            try:
                t = Table(path, expected=digest)
                unit = np.all(t.lo == 0) and np.all(t.hi == 1)
                if not unit:
                    m.update(input=None, output=None, category="unknown")
                measure(db, t, m, reference(items, m) if unit else None)
                if m["validation"] != "passed":
                    raise ValueError("Reference interpolation check failed")
                row = dict(
                    m,
                    paths=[path],
                    equivalent=None,
                    look_id=digest,
                    imported=db.execute(
                        "SELECT imported FROM library WHERE id=?", (digest,)
                    ).fetchone()[0],
                )
                rows[digest] = row
                if m["input"] and m["output"]:
                    key = (m["input"], m["input_gamut"], m["output"], m["model"])
                    values = t(grid(13))
                    group = groups.setdefault(key, [])
                    for prior, samples in group:
                        err = np.abs(values - samples)
                        if (
                            err.max() < 2e-5
                            or (np.sqrt(np.mean(err**2)) < 0.002 and err.max() < 0.04)
                            or (
                                m["url"] == PACK
                                and prior["url"] == PACK
                                and prior["name"] == m["name"]
                            )
                        ):
                            row.update(
                                equivalent=prior["id"],
                                look_id=prior["look_id"],
                                common_grid_rms=float(np.sqrt(np.mean(err**2))),
                            )
                            break
                    group.append((row, values))
            except (OSError, ValueError, RuntimeError, IndexError) as e:
                errors[path] = str(e)
    counts = {
        r["look_id"]
        for r in rows.values()
        if r["category"] in ART and r["derivatives"] is True
    }
    dump(
        folder / "manifest.json",
        dict(
            files=len(items),
            unique=len(rows),
            distinct_looks=len(counts),
            entries=list(rows.values()),
            errors=errors,
        ),
    )
    return dict(
        files=len(items),
        unique=len(rows),
        distinct_looks=len(counts),
        errors=len(errors),
    )
