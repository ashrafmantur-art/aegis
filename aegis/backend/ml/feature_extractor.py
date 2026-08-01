"""
ml/feature_extractor.py
========================
Single source of truth for turning a file on disk into:

  1. `StaticFeatures` -- a rich, JSON-serializable dict used for the human
     -facing report (PE headers, sections, imports, strings, IOCs, ...).
  2. A fixed-length numeric vector (via `vectorize`) used as ML model input.

Both `app/api/v1/scan.py` (serving) and `ml/training/train.py` (training)
import this module so the exact same feature logic runs at train time and
at inference time. That symmetry matters more than almost anything else in
a static-analysis ML pipeline -- "training/serving skew" (the model seeing
differently-computed features live vs. in training) is one of the most
common reasons a static malware classifier looks great offline and then
performs terribly in production.

Dependencies: pefile, lief, python-magic. All three are optional at import
time -- if a dependency is missing or a file is malformed (very common with
real malware, which often intentionally breaks parsers), we degrade
gracefully instead of raising, and record what happened in `errors`.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import pefile
except ImportError:  # pragma: no cover
    pefile = None

try:
    import lief
    lief.logging.disable()
except ImportError:  # pragma: no cover
    lief = None

try:
    import magic as _magic
except ImportError:  # pragma: no cover
    _magic = None


# ---------------------------------------------------------------------------
# Suspicious API catalogue
# ---------------------------------------------------------------------------
# A curated list of Win32 APIs that are disproportionately common in
# malicious PE files. This mirrors the kind of public heuristic lists used
# by open-source static analysis tools (e.g. capa, PEStudio's "suspicious
# imports" panel). Presence of one of these is a *signal*, not proof --
# plenty of legitimate software calls VirtualAlloc or InternetOpenUrlA.
SUSPICIOUS_APIS: dict[str, dict[str, str]] = {
    # Process / memory manipulation
    "VirtualAlloc": {"category": "process_manipulation", "mitre": "T1055"},
    "VirtualAllocEx": {"category": "process_manipulation", "mitre": "T1055"},
    "VirtualProtect": {"category": "process_manipulation", "mitre": "T1055"},
    "WriteProcessMemory": {"category": "process_manipulation", "mitre": "T1055"},
    "CreateRemoteThread": {"category": "process_manipulation", "mitre": "T1055"},
    "NtUnmapViewOfSection": {"category": "process_manipulation", "mitre": "T1055.012"},
    "QueueUserAPC": {"category": "process_manipulation", "mitre": "T1055.004"},
    "SetThreadContext": {"category": "process_manipulation", "mitre": "T1055"},
    # Persistence
    "RegSetValueExA": {"category": "persistence", "mitre": "T1547.001"},
    "RegSetValueExW": {"category": "persistence", "mitre": "T1547.001"},
    "RegCreateKeyExA": {"category": "persistence", "mitre": "T1547.001"},
    "CreateServiceA": {"category": "persistence", "mitre": "T1543.003"},
    "CreateServiceW": {"category": "persistence", "mitre": "T1543.003"},
    # Anti-analysis / evasion
    "IsDebuggerPresent": {"category": "anti_debug", "mitre": "T1622"},
    "CheckRemoteDebuggerPresent": {"category": "anti_debug", "mitre": "T1622"},
    "OutputDebugStringA": {"category": "anti_debug", "mitre": "T1622"},
    "NtQueryInformationProcess": {"category": "anti_debug", "mitre": "T1622"},
    "GetTickCount": {"category": "anti_sandbox", "mitre": "T1497.003"},
    "Sleep": {"category": "anti_sandbox", "mitre": "T1497.003"},
    # Networking / C2
    "InternetOpenA": {"category": "network", "mitre": "T1071"},
    "InternetOpenUrlA": {"category": "network", "mitre": "T1071"},
    "InternetReadFile": {"category": "network", "mitre": "T1071"},
    "URLDownloadToFileA": {"category": "network", "mitre": "T1105"},
    "URLDownloadToFileW": {"category": "network", "mitre": "T1105"},
    "WinHttpOpen": {"category": "network", "mitre": "T1071"},
    "send": {"category": "network", "mitre": "T1071"},
    "recv": {"category": "network", "mitre": "T1071"},
    "connect": {"category": "network", "mitre": "T1071"},
    "WSAStartup": {"category": "network", "mitre": "T1071"},
    # Keylogging / input capture
    "SetWindowsHookExA": {"category": "input_capture", "mitre": "T1056.001"},
    "SetWindowsHookExW": {"category": "input_capture", "mitre": "T1056.001"},
    "GetAsyncKeyState": {"category": "input_capture", "mitre": "T1056.001"},
    "GetKeyState": {"category": "input_capture", "mitre": "T1056.001"},
    "GetForegroundWindow": {"category": "input_capture", "mitre": "T1056.001"},
    "MapVirtualKeyA": {"category": "input_capture", "mitre": "T1056.001"},
    # Crypto / ransomware-adjacent
    "CryptEncrypt": {"category": "crypto", "mitre": "T1486"},
    "CryptAcquireContextA": {"category": "crypto", "mitre": "T1486"},
    "CryptGenKey": {"category": "crypto", "mitre": "T1486"},
    # Execution / dropping / lateral movement
    "WinExec": {"category": "execution", "mitre": "T1059"},
    "ShellExecuteA": {"category": "execution", "mitre": "T1059"},
    "ShellExecuteW": {"category": "execution", "mitre": "T1059"},
    "CreateProcessA": {"category": "execution", "mitre": "T1059"},
    "CreateProcessW": {"category": "execution", "mitre": "T1059"},
    "WriteFile": {"category": "dropper", "mitre": "T1105"},
    "MoveFileA": {"category": "dropper", "mitre": "T1105"},
    "CopyFileA": {"category": "dropper", "mitre": "T1105"},
    # Discovery
    "GetSystemDirectoryA": {"category": "discovery", "mitre": "T1082"},
    "GetVolumeInformationA": {"category": "discovery", "mitre": "T1082"},
    "EnumProcesses": {"category": "discovery", "mitre": "T1057"},
}

_URL_RE = re.compile(rb"(?:https?|ftp)://[\w\-.:/%?=&#]{4,256}", re.IGNORECASE)
_IP_RE = re.compile(rb"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_REGISTRY_RE = re.compile(
    rb"(?:HKEY_[A-Z_]+|SOFTWARE\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Run)", re.IGNORECASE
)
_RANSOM_KEYWORDS = [
    b"your files have been encrypted", b"decrypt", b"bitcoin", b"ransom",
    b"restore your files", b"private key", b"pay the fee",
]
_ASCII_STRING_RE = re.compile(rb"[\x20-\x7e]{4,}")
_UNICODE_STRING_RE = re.compile(rb"(?:[\x20-\x7e]\x00){4,}")

# ---------------------------------------------------------------------------
# Fileless / "living off the land" script indicators
# ---------------------------------------------------------------------------
# Static PE analysis (sections, imports, entropy) doesn't apply to
# fileless malware almost by definition -- it runs as a script or directly
# in memory rather than shipping as its own PE payload. This is a
# separate, text-pattern-based signal so script-carrier files (.ps1,
# .vbs, .js, or a script blob embedded in something else, e.g. an Office
# macro dumped to a container format) get *something* better than "no PE,
# therefore benign". Each entry is a well-known, widely documented
# indicator (PowerShell encoded-command execution, reflective assembly
# loading, VBS/JS living-off-the-land patterns) -- presence is a signal,
# same caveat as SUSPICIOUS_APIS: plenty of legitimate admin scripts use
# Invoke-Expression or WebClient too.
SCRIPT_INDICATORS: dict[str, dict[str, str]] = {
    # PowerShell: encoded/obfuscated execution
    rb"-enc(?:odedcommand)?\b": {"label": "PowerShell -EncodedCommand (base64 obfuscated execution)", "mitre": "T1059.001"},
    rb"FromBase64String": {"label": "Base64 payload decoding", "mitre": "T1027"},
    rb"Invoke-Expression|(?<![\w-])IEX(?![\w-])": {"label": "Invoke-Expression / IEX (dynamic code execution)", "mitre": "T1059.001"},
    rb"-nop\b|-noprofile\b|-w(?:indowstyle)?\s+hidden|-nologo\b": {"label": "PowerShell hidden/no-profile execution flags", "mitre": "T1564.003"},
    rb"System\.Reflection\.Assembly|Reflection\.Assembly]::Load": {"label": ".NET reflective assembly loading (in-memory execution)", "mitre": "T1620"},
    rb"Invoke-Mimikatz|Invoke-ReflectivePEInjection": {"label": "Known offensive PowerShell tooling signature", "mitre": "T1059.001"},
    rb"Net\.WebClient|DownloadString|DownloadFile|Invoke-WebRequest": {"label": "Remote payload download cmdlet", "mitre": "T1105"},
    rb"Bypass\s+-?ExecutionPolicy|ExecutionPolicy\s+Bypass": {"label": "Execution-policy bypass", "mitre": "T1059.001"},
    # VBScript / JScript (classic script-dropper vectors)
    rb"WScript\.Shell|Wscript\.Shell": {"label": "WScript.Shell (script-based command execution)", "mitre": "T1059.005"},
    rb"ActiveXObject": {"label": "ActiveXObject instantiation (script-based COM abuse)", "mitre": "T1059.005"},
    rb"AutoOpen|Document_Open|AutoExec": {"label": "Office macro auto-execution hook", "mitre": "T1137"},
    rb"Shell\.Application": {"label": "Shell.Application COM object (script-based execution)", "mitre": "T1059.005"},
    # Obfuscated JS
    rb"unescape\(|String\.fromCharCode\(|eval\(": {"label": "Obfuscated/dynamically-evaluated script content", "mitre": "T1027"},
}
_SCRIPT_INDICATOR_PATTERNS = [
    (re.compile(pattern, re.IGNORECASE), meta) for pattern, meta in SCRIPT_INDICATORS.items()
]
_SCRIPT_EXTENSIONS = {"ps1", "vbs", "vbe", "js", "jse", "wsf", "hta", "bat", "cmd"}

# Fixed feature vector layout. Keep this list append-only and versioned --
# changing the order/length invalidates every previously trained model.
FEATURE_VECTOR_VERSION = 1
FEATURE_NAMES: list[str] = [
    "file_size", "overall_entropy", "is_pe",
    "num_sections", "num_imported_dlls", "num_imported_apis",
    "num_suspicious_apis", "max_section_entropy", "avg_section_entropy",
    "has_high_entropy_section", "num_exports", "is_signed",
    "timestamp_year", "has_debug_dir", "has_resources", "has_tls",
    "num_ascii_strings", "num_unicode_strings", "num_urls", "num_ips",
    "num_registry_refs", "has_ransom_keywords",
    "category_process_manipulation", "category_persistence",
    "category_anti_debug", "category_anti_sandbox", "category_network",
    "category_input_capture", "category_crypto", "category_execution",
    "category_dropper", "category_discovery",
]


@dataclass
class StaticFeatures:
    file_name: str
    file_size: int
    file_type: str
    mime_type: str
    hashes: dict[str, str]
    entropy: float
    is_pe: bool
    pe: dict[str, Any] | None = None
    strings: dict[str, Any] = field(default_factory=dict)
    suspicious_apis: list[dict[str, str]] = field(default_factory=list)
    packing_indicators: dict[str, Any] = field(default_factory=dict)
    script_indicators: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    length = len(data)
    entropy = 0.0
    for count in counts.values():
        p = count / length
        entropy -= p * math.log2(p)
    return round(entropy, 4)


def compute_hashes(data: bytes) -> dict[str, str]:
    return {
        "md5": hashlib.md5(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def detect_file_type(data: bytes) -> tuple[str, str]:
    """Returns (human_readable_description, mime_type)."""
    if _magic is not None:
        try:
            description = _magic.from_buffer(data)
            mime = _magic.from_buffer(data, mime=True)
            return description, mime
        except Exception:
            pass
    # Fallback if libmagic / python-magic isn't available: sniff a few
    # well-known magic bytes ourselves so the endpoint still works.
    if data[:2] == b"MZ":
        return "PE32 executable (fallback sniff, install libmagic for detail)", "application/x-dosexec"
    if data[:4] == b"\x7fELF":
        return "ELF executable", "application/x-executable"
    if data[:4] == b"%PDF":
        return "PDF document", "application/pdf"
    return "data", "application/octet-stream"


def extract_strings(data: bytes) -> dict[str, Any]:
    ascii_matches = _ASCII_STRING_RE.findall(data)
    unicode_matches = _UNICODE_STRING_RE.findall(data)

    urls = sorted({m.decode(errors="ignore") for m in _URL_RE.findall(data)})[:25]
    ips = sorted({m.decode(errors="ignore") for m in _IP_RE.findall(data)})[:25]
    registry_refs = sorted({m.decode(errors="ignore") for m in _REGISTRY_RE.findall(data)})[:25]
    lowered = data.lower()
    ransom_hits = [kw.decode() for kw in _RANSOM_KEYWORDS if kw in lowered]

    # Longest ASCII strings tend to be the most informative for a human
    # reviewer (config blobs, C2 domains, mutex names, error messages).
    top_strings = sorted(
        {m.decode(errors="ignore") for m in ascii_matches}, key=len, reverse=True
    )[:40]

    return {
        "ascii_count": len(ascii_matches),
        "unicode_count": len(unicode_matches),
        "top_strings": top_strings,
        "iocs": {
            "urls": urls,
            "ips": ips,
            "registry_keys": registry_refs,
            "ransom_note_keywords_found": ransom_hits,
        },
    }


def detect_script_indicators(data: bytes, file_name: str = "") -> dict[str, Any]:
    """
    Scans raw bytes for well-known fileless/"living off the land" script
    patterns (see SCRIPT_INDICATORS above). Runs on every file regardless
    of type -- cheap regex passes over content already read into memory --
    but is most meaningful for script carriers (.ps1/.vbs/.js/.hta/...)
    or any file with a script blob embedded in it (macro dumped to text,
    an HTA polyglot, etc). A PE binary matching a couple of these by
    coincidence (e.g. a legitimate installer that shells out) is expected
    and fine -- `likely_fileless` requires either several distinct hits or
    a script-typed extension, not a single incidental match.
    """
    hits: list[dict[str, str]] = []
    for pattern, meta in _SCRIPT_INDICATOR_PATTERNS:
        if pattern.search(data):
            hits.append({"pattern": meta["label"], "mitre": meta["mitre"]})

    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    is_script_extension = ext in _SCRIPT_EXTENSIONS

    return {
        "is_script_extension": is_script_extension,
        "indicators": hits,
        "likely_fileless": is_script_extension and len(hits) >= 1 or len(hits) >= 3,
    }


def _pe_imports(pe: "pefile.PE") -> tuple[list[str], dict[str, list[str]], list[str]]:
    dlls: list[str] = []
    imports_by_dll: dict[str, list[str]] = {}
    all_apis: list[str] = []
    if not hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        return dlls, imports_by_dll, all_apis
    for entry in pe.DIRECTORY_ENTRY_IMPORT:
        dll_name = entry.dll.decode(errors="ignore") if entry.dll else "UNKNOWN"
        dlls.append(dll_name)
        apis = []
        for imp in entry.imports:
            name = imp.name.decode(errors="ignore") if imp.name else f"ordinal_{imp.ordinal}"
            apis.append(name)
            all_apis.append(name)
        imports_by_dll[dll_name] = apis
    return dlls, imports_by_dll, all_apis


def _compiler_info(pe: "pefile.PE") -> dict[str, Any]:
    info: dict[str, Any] = {
        "linker_version": f"{pe.OPTIONAL_HEADER.MajorLinkerVersion}.{pe.OPTIONAL_HEADER.MinorLinkerVersion}",
        "rich_header_hash": None,
        "compiler_guess": "unknown",
    }
    try:
        rich = pe.parse_rich_header()
        if rich and rich.get("checksum"):
            info["rich_header_hash"] = hex(rich["checksum"])
    except Exception:
        pass
    # Very rough compiler fingerprinting from the linker version -- real
    # toolchain identification needs the full rich-header @comp.id table.
    major = pe.OPTIONAL_HEADER.MajorLinkerVersion
    if major >= 14:
        info["compiler_guess"] = "MSVC (Visual Studio 2015+)"
    elif major in (12, 11, 10):
        info["compiler_guess"] = "MSVC (Visual Studio 2010-2013)"
    elif major == 9:
        info["compiler_guess"] = "MSVC (Visual Studio 2008 or MinGW)"
    return info


def _digital_signature(file_path: str, pe: "pefile.PE") -> dict[str, Any]:
    result: dict[str, Any] = {"is_signed": False, "signer": None, "issuer": None, "note": None}
    try:
        security_dir = pe.OPTIONAL_HEADER.DATA_DIRECTORY[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_SECURITY"]
        ]
        result["is_signed"] = bool(security_dir.VirtualAddress and security_dir.Size)
    except Exception:
        pass

    if lief is not None:
        try:
            binary = lief.parse(file_path)
            if binary is not None and getattr(binary, "has_signatures", False):
                result["is_signed"] = True
                sig = binary.signatures[0]
                signer_cert = sig.signers[0].cert if sig.signers else None
                if signer_cert is not None:
                    result["signer"] = str(signer_cert.subject)
                    result["issuer"] = str(signer_cert.issuer)
        except Exception as exc:  # malformed cert tables are common
            result["note"] = f"LIEF signature parse failed: {exc}"

    if result["is_signed"] and result["signer"] is None:
        result["note"] = (result["note"] or "") + " Signature present but signer details unavailable."
    if not result["is_signed"]:
        result["note"] = "No embedded Authenticode signature found."
    # NOTE: this checks for presence of a signature, not full chain-of-trust
    # validation (revocation / CA trust) -- that requires OS crypto APIs.
    result["note"] = result["note"].strip()
    return result


def _parse_pe(file_path: str, data: bytes) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    if pefile is None:
        return None, ["pefile is not installed; skipping PE structural analysis"]
    try:
        pe = pefile.PE(data=data, fast_load=True)
        pe.parse_data_directories(
            directories=[
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DEBUG"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_TLS"],
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_SECURITY"],
            ]
        )
    except Exception as exc:
        return None, [f"Not a valid/parsable PE file: {exc}"]

    try:
        sections = []
        for section in pe.sections:
            sections.append({
                "name": section.Name.decode(errors="ignore").rstrip("\x00"),
                "virtual_size": section.Misc_VirtualSize,
                "raw_size": section.SizeOfRawData,
                "entropy": round(section.get_entropy(), 4),
                "md5": section.get_hash_md5(),
                "executable": bool(section.Characteristics & 0x20000000),
                "writable": bool(section.Characteristics & 0x80000000),
            })

        dlls, imports_by_dll, all_apis = _pe_imports(pe)

        exports = []
        if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
            exports = [
                exp.name.decode(errors="ignore") for exp in pe.DIRECTORY_ENTRY_EXPORT.symbols if exp.name
            ][:100]

        timestamp = pe.FILE_HEADER.TimeDateStamp
        try:
            compile_time = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            compile_time = None

        pe_info: dict[str, Any] = {
            "machine": pefile.MACHINE_TYPE.get(pe.FILE_HEADER.Machine, str(pe.FILE_HEADER.Machine)),
            "subsystem": pefile.SUBSYSTEM_TYPE.get(pe.OPTIONAL_HEADER.Subsystem, str(pe.OPTIONAL_HEADER.Subsystem)),
            "entry_point": hex(pe.OPTIONAL_HEADER.AddressOfEntryPoint),
            "image_base": hex(pe.OPTIONAL_HEADER.ImageBase),
            "compile_timestamp": compile_time,
            "is_dll": pe.is_dll(),
            "is_exe": pe.is_exe(),
            "is_driver": pe.is_driver(),
            "compiler_info": _compiler_info(pe),
            "sections": sections,
            "imported_dlls": dlls,
            "imported_apis_by_dll": imports_by_dll,
            "imported_apis_flat": all_apis,
            "exports": exports,
            "has_debug_dir": hasattr(pe, "DIRECTORY_ENTRY_DEBUG") and len(pe.DIRECTORY_ENTRY_DEBUG) > 0,
            "has_resources": hasattr(pe, "DIRECTORY_ENTRY_RESOURCE"),
            "has_tls": hasattr(pe, "DIRECTORY_ENTRY_TLS"),
            "digital_signature": _digital_signature(file_path, pe),
        }
        return pe_info, errors
    finally:
        pe.close()


def _packing_indicators(pe_info: dict[str, Any] | None, overall_entropy: float) -> dict[str, Any]:
    indicators: dict[str, Any] = {
        "likely_packed": False,
        "high_entropy_sections": [],
        "reasons": [],
    }
    if overall_entropy >= 7.2:
        indicators["likely_packed"] = True
        indicators["reasons"].append(f"Overall file entropy is very high ({overall_entropy}/8.0)")

    if pe_info:
        sections = pe_info.get("sections", [])
        for section in sections:
            if section["entropy"] >= 7.2:
                indicators["high_entropy_sections"].append(section["name"])
        if indicators["high_entropy_sections"]:
            indicators["likely_packed"] = True
            indicators["reasons"].append(
                f"{len(indicators['high_entropy_sections'])} section(s) with entropy >= 7.2 "
                "(typical of packed/encrypted/compressed code)"
            )
        common_packer_sections = {".upx0", ".upx1", ".aspack", ".petite", ".themida", ".vmp0", ".vmp1"}
        found_names = {s["name"].lower() for s in sections}
        matched = common_packer_sections & found_names
        if matched:
            indicators["likely_packed"] = True
            indicators["reasons"].append(f"Known packer section name(s) found: {sorted(matched)}")
        if len(sections) <= 2:
            indicators["reasons"].append("Unusually low section count for a native PE")

    return indicators


def extract_static_features(file_path: str) -> StaticFeatures:
    """Main entry point: read a file from disk and return `StaticFeatures`."""
    path = Path(file_path)
    data = path.read_bytes()

    file_type, mime_type = detect_file_type(data)
    hashes = compute_hashes(data)
    overall_entropy = shannon_entropy(data)
    is_pe = data[:2] == b"MZ"

    pe_info: dict[str, Any] | None = None
    errors: list[str] = []
    if is_pe:
        pe_info, errors = _parse_pe(str(path), data)

    strings_info = extract_strings(data)
    script_indicators = detect_script_indicators(data, file_name=path.name)

    suspicious_hits: list[dict[str, str]] = []
    if pe_info:
        for api in pe_info.get("imported_apis_flat", []):
            meta = SUSPICIOUS_APIS.get(api)
            if meta:
                suspicious_hits.append({"api": api, **meta})

    packing = _packing_indicators(pe_info, overall_entropy)

    return StaticFeatures(
        file_name=path.name,
        file_size=len(data),
        file_type=file_type,
        mime_type=mime_type,
        hashes=hashes,
        entropy=overall_entropy,
        is_pe=is_pe,
        pe=pe_info,
        strings=strings_info,
        suspicious_apis=suspicious_hits,
        packing_indicators=packing,
        script_indicators=script_indicators,
        errors=errors,
    )


def vectorize(features: StaticFeatures) -> list[float]:
    """
    Turn `StaticFeatures` into the fixed-length numeric vector the ML models
    consume. Order MUST match `FEATURE_NAMES`. This function is called
    identically during training (ml/dataset_loader.py) and serving
    (ml/predict.py) so the model always sees the same feature semantics.
    """
    pe = features.pe or {}
    sections = pe.get("sections", [])
    section_entropies = [s["entropy"] for s in sections] if sections else [0.0]

    category_counts = Counter(hit["category"] for hit in features.suspicious_apis)

    compile_year = 0
    ts = pe.get("compile_timestamp")
    if ts:
        try:
            compile_year = datetime.fromisoformat(ts).year
        except ValueError:
            compile_year = 0

    vector = [
        float(features.file_size),
        float(features.entropy),
        1.0 if features.is_pe else 0.0,
        float(len(sections)),
        float(len(pe.get("imported_dlls", []))),
        float(len(pe.get("imported_apis_flat", []))),
        float(len(features.suspicious_apis)),
        float(max(section_entropies)),
        float(sum(section_entropies) / len(section_entropies)),
        1.0 if features.packing_indicators.get("likely_packed") else 0.0,
        float(len(pe.get("exports", []))),
        1.0 if pe.get("digital_signature", {}).get("is_signed") else 0.0,
        float(compile_year),
        1.0 if pe.get("has_debug_dir") else 0.0,
        1.0 if pe.get("has_resources") else 0.0,
        1.0 if pe.get("has_tls") else 0.0,
        float(features.strings.get("ascii_count", 0)),
        float(features.strings.get("unicode_count", 0)),
        float(len(features.strings.get("iocs", {}).get("urls", []))),
        float(len(features.strings.get("iocs", {}).get("ips", []))),
        float(len(features.strings.get("iocs", {}).get("registry_keys", []))),
        1.0 if features.strings.get("iocs", {}).get("ransom_note_keywords_found") else 0.0,
        float(category_counts.get("process_manipulation", 0)),
        float(category_counts.get("persistence", 0)),
        float(category_counts.get("anti_debug", 0)),
        float(category_counts.get("anti_sandbox", 0)),
        float(category_counts.get("network", 0)),
        float(category_counts.get("input_capture", 0)),
        float(category_counts.get("crypto", 0)),
        float(category_counts.get("execution", 0)),
        float(category_counts.get("dropper", 0)),
        float(category_counts.get("discovery", 0)),
    ]
    assert len(vector) == len(FEATURE_NAMES), "vector/FEATURE_NAMES length mismatch"
    return vector
