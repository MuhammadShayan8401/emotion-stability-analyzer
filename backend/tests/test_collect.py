"""merge_collections.py reads zips from strangers: it must accept the page's real format and reject anything else."""
import io
import sys
import zipfile
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@pytest.fixture()
def merge():
    sys.path.insert(0, str(SCRIPTS))
    import merge_collections

    return merge_collections


def _zip(path, jpeg, person="aabbccdd", extra=None, consent=True, csv_rows=None, names=None):
    names = names or [f"images/{person}__happy_001.jpg", f"images/{person}__sad_001.jpg"]
    rows = csv_rows or [f"{n},{n.split('__')[1].split('_')[0]},{person},bright,bright" for n in names]
    with zipfile.ZipFile(path, "w") as z:
        for n in names:
            z.writestr(n, jpeg)
        z.writestr("labels.csv", "path,label,person,group,lighting\n" + "\n".join(rows) + "\n")
        if consent:
            z.writestr("consent.txt", f"version: v1\nperson_id: {person}\nagreed_at: 2026-12-10T00:00:00Z\n")
        for n, data in (extra or {}).items():
            z.writestr(n, data)
    return path


def _read(merge, path):
    rows, consents, skipped = [], {}, Counter()
    merge.read_zip(path, rows, consents, skipped)
    return rows, consents, skipped


def test_accepts_the_pages_format(merge, tmp_path, face_jpeg):
    rows, consents, skipped = _read(merge, _zip(tmp_path / "a.zip", face_jpeg))
    assert len(rows) == 2 and set(consents) == {"aabbccdd"} and not skipped
    assert {r["label"] for r in rows} == {"happy", "sad"} and rows[0]["group"] == "bright" and rows[0]["img"].ndim == 3


def test_rejects_zip_without_consent(merge, tmp_path, face_jpeg):
    rows, _, skipped = _read(merge, _zip(tmp_path / "a.zip", face_jpeg, consent=False))
    assert rows == [] and any("consent" in k for k in skipped)


def test_rejects_path_tricks_and_mismatched_rows(merge, tmp_path, face_jpeg):
    evil = ["images/../../evil.jpg", "/etc/passwd", "images/aabbccdd__angry_001.jpg", "images/aabbccdd__happy_001.jpg.exe"]
    z = _zip(tmp_path / "a.zip", face_jpeg, names=["images/aabbccdd__happy_001.jpg"],
             csv_rows=[f"{n},happy,aabbccdd,x,x" for n in evil] + ["images/aabbccdd__happy_001.jpg,sad,aabbccdd,x,x"],  # last: label contradicts filename
             extra={n: face_jpeg for n in evil if not n.startswith("/")})
    rows, _, skipped = _read(merge, z)
    assert rows == [] and sum(skipped.values()) >= 5


def test_rejects_person_id_not_matching_consent(merge, tmp_path, face_jpeg):
    z = _zip(tmp_path / "a.zip", face_jpeg, person="aabbccdd", names=["images/11223344__happy_001.jpg"], csv_rows=["images/11223344__happy_001.jpg,happy,11223344,b,b"])
    rows, _, skipped = _read(merge, z)
    assert rows == [] and any("person id" in k for k in skipped)


def test_rejects_oversized_and_undecodable_images(merge, tmp_path, face_jpeg):
    z = _zip(tmp_path / "a.zip", b"not a jpeg at all")
    rows, _, skipped = _read(merge, z)
    assert rows == [] and skipped["undecodable image"] == 2
    big = _zip(tmp_path / "b.zip", face_jpeg + b"\0" * 500_000)
    assert _read(merge, big)[0] == [] and _read(merge, big)[2]["image too large"] == 2


def test_not_a_zip_and_csv_injection_in_group(merge, tmp_path, face_jpeg):
    (tmp_path / "x.zip").write_bytes(b"junk")
    assert _read(merge, tmp_path / "x.zip")[0] == []
    z = _zip(tmp_path / "a.zip", face_jpeg, csv_rows=["images/aabbccdd__happy_001.jpg,happy,aabbccdd,=cmd|' /C calc'!A0,bright"], names=["images/aabbccdd__happy_001.jpg"])
    rows, _, _ = _read(merge, z)
    assert rows[0]["group"] == "cmdCcalcA0" or "=" not in rows[0]["group"]  # group is reduced to [A-Za-z0-9_-]
