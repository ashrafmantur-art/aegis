"""Tests for the hash-based dedup cache in app/services/scan_pipeline.py.

find_cached_completed_scan() needs a real database session (it's a query),
so it isn't covered here -- that's integration-test territory, not a fast
unit test. clone_cached_analysis() is pure attribute-copying and is fully
testable without a database using plain SimpleNamespace stand-ins (duck
typing -- the function never does anything ScanResult-specific like
calling ORM methods, it only reads/writes attributes by name).
"""

from types import SimpleNamespace

from app.services.scan_pipeline import clone_cached_analysis


def _cached_scan(**overrides) -> SimpleNamespace:
    defaults = dict(
        id="cached-scan-id",
        file_type="PE32 executable",
        md5="d41d8cd98f00b204e9800998ecf8427e",
        sha1="da39a3ee5e6b4b0d3255bfef95601890afd80709",
        sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        entropy=6.5,
        predicted_family="trojan",
        confidence_score=0.87,
        risk_level="high",
        yara_matches=[{"rule": "packed_binary"}],
        suspicious_apis=[{"api": "GetAsyncKeyState"}],
        static_analysis={"pe": {"is_dll": False}, "model_name": "random_forest"},
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _new_scan() -> SimpleNamespace:
    return SimpleNamespace(status="processing", completed_at=None)


def test_clone_copies_all_analysis_fields():
    cached = _cached_scan()
    scan = _new_scan()
    clone_cached_analysis(scan, cached)

    assert scan.file_type == cached.file_type
    assert scan.md5 == cached.md5
    assert scan.sha1 == cached.sha1
    assert scan.sha256 == cached.sha256
    assert scan.entropy == cached.entropy
    assert scan.predicted_family == cached.predicted_family
    assert scan.confidence_score == cached.confidence_score
    assert scan.risk_level == cached.risk_level
    assert scan.yara_matches == cached.yara_matches
    assert scan.suspicious_apis == cached.suspicious_apis
    assert scan.static_analysis == cached.static_analysis


def test_clone_marks_the_new_scan_completed():
    cached = _cached_scan()
    scan = _new_scan()
    clone_cached_analysis(scan, cached)
    assert scan.status == "completed"
    assert scan.completed_at is not None


def test_clone_does_not_alias_the_static_analysis_dict():
    # Each row needs its own dict -- mutating one scan's static_analysis
    # later (e.g. a future feature that annotates it) must not leak into
    # every other scan that was ever cloned from the same cached result.
    cached = _cached_scan()
    scan = _new_scan()
    clone_cached_analysis(scan, cached)

    scan.static_analysis["extra"] = "only on the clone"
    assert "extra" not in cached.static_analysis
