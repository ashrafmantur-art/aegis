"""Tests for ml/feature_extractor.py's pure functions -- entropy, hashing,
and string/IOC extraction. Deliberately avoids anything that needs
pefile/lief/python-magic (optional dependencies the extractor degrades
gracefully without) so this file runs anywhere Python does.
"""

import hashlib

from ml.feature_extractor import compute_hashes, extract_strings, shannon_entropy


def test_entropy_of_empty_data_is_zero():
    assert shannon_entropy(b"") == 0.0


def test_entropy_of_uniform_byte_is_zero():
    # A single repeated byte carries no information -- lowest possible entropy.
    assert shannon_entropy(b"A" * 1000) == 0.0


def test_entropy_of_all_256_byte_values_is_maximal():
    # Every possible byte value equally represented -> exactly 8 bits/byte.
    assert shannon_entropy(bytes(range(256)) * 4) == 8.0


def test_entropy_is_between_zero_and_eight_for_mixed_data():
    entropy = shannon_entropy(b"The quick brown fox jumps over the lazy dog" * 3)
    assert 0.0 < entropy < 8.0


def test_compute_hashes_match_stdlib_hashlib():
    data = b"AI Based Malware Detection test payload \x00\x01\x02"
    hashes = compute_hashes(data)
    assert hashes["md5"] == hashlib.md5(data).hexdigest()
    assert hashes["sha1"] == hashlib.sha1(data).hexdigest()
    assert hashes["sha256"] == hashlib.sha256(data).hexdigest()


def test_extract_strings_returns_full_urls_not_just_the_scheme():
    # Regression test: _URL_RE originally had a capturing group around
    # just the scheme (https?|ftp), and re.findall() on a pattern with a
    # capturing group returns only the group's content -- so every
    # extracted "URL" was silently truncated to the word "http". See
    # feature_extractor.py's _URL_RE definition.
    sample = b"beacon to http://evil.example.com/payload.bin for updates"
    result = extract_strings(sample)
    assert result["iocs"]["urls"] == ["http://evil.example.com/payload.bin"]


def test_extract_strings_finds_multiple_url_schemes():
    sample = b"primary https://c2.example.net:8443/beacon?id=1 backup ftp://10.0.0.5/drop"
    urls = extract_strings(sample)["iocs"]["urls"]
    assert "https://c2.example.net:8443/beacon?id=1" in urls
    assert "ftp://10.0.0.5/drop" in urls


def test_extract_strings_finds_ip_addresses():
    sample = b"connect to 192.168.1.100 then fall back to 10.0.0.5"
    ips = extract_strings(sample)["iocs"]["ips"]
    assert set(ips) == {"192.168.1.100", "10.0.0.5"}


def test_extract_strings_finds_registry_keys():
    sample = b"persists via HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"
    keys = extract_strings(sample)["iocs"]["registry_keys"]
    assert "HKEY_LOCAL_MACHINE" in keys


def test_extract_strings_detects_ransom_keywords():
    sample = b"Your files have been encrypted. Send bitcoin to restore your files."
    hits = extract_strings(sample)["iocs"]["ransom_note_keywords_found"]
    assert len(hits) > 0


def test_extract_strings_no_false_positive_iocs_on_clean_text():
    sample = b"This is just a normal log message with no indicators at all here."
    iocs = extract_strings(sample)["iocs"]
    assert iocs["urls"] == []
    assert iocs["ips"] == []
    assert iocs["registry_keys"] == []
    assert iocs["ransom_note_keywords_found"] == []
