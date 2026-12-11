#!/usr/bin/env python3
"""Verify kernel Module.symvers and patches against the pdx234 KMI baseline."""
import argparse
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE = ROOT / "configs" / "kmi-baseline-pdx234.symvers.gz"
DEFAULT_SYMVERS = ROOT / "dist" / "Module.symvers"
DEFAULT_DIFF = ROOT / "dist" / "applied-kernel.diff"

PROTECTED_HEADERS = {
    "include/linux/cred.h",
    "include/linux/fs.h",
    "include/linux/lz4.h",
    "include/linux/mm_types.h",
    "include/linux/mount.h",
    "include/linux/sched.h",
    "include/linux/skbuff.h",
}


def load_symvers(path: Path) -> dict[str, tuple[str, str]]:
    opener = gzip.open if path.suffix == ".gz" else open
    symbols: dict[str, tuple[str, str]] = {}
    with opener(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 3:
                crc, name, mod = parts[0].lower(), parts[1], parts[2]
                symbols[name] = (crc, mod)
    return symbols


def check_diff_headers(diff_path: Path) -> list[str]:
    if not diff_path.is_file():
        return []
    violations: list[str] = []
    with diff_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("diff --git "):
                parts = line.strip().split()
                if len(parts) >= 3 and parts[2].startswith("a/"):
                    rel = parts[2][2:]
                    if rel in PROTECTED_HEADERS:
                        violations.append(rel)
    return violations


def check_abi_lists(kernel_dir: Path, built: dict[str, tuple[str, str]]) -> list[str]:
    missing: list[str] = []
    for name in ("abi_gki_aarch64", "abi_gki_aarch64_sony"):
        list_path = kernel_dir / "android" / name
        if not list_path.is_file():
            continue
        for raw in list_path.read_text(encoding="utf-8").splitlines():
            sym = raw.strip()
            if not sym or sym.startswith("#") or sym.startswith("["):
                continue
            if sym not in built:
                missing.append(f"{name}:{sym}")
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symvers", nargs="?", type=Path, default=DEFAULT_SYMVERS)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--diff", type=Path, default=DEFAULT_DIFF)
    parser.add_argument("--kernel-dir", type=Path, default=ROOT / "work" / "kernel")
    parser.add_argument("--skip-symvers", action="store_true")
    args = parser.parse_args()

    errors: list[str] = []

    header_hits = check_diff_headers(args.diff)
    if header_hits:
        errors.append(f"Protected kernel headers modified in {args.diff}: {', '.join(header_hits)}")

    if not args.skip_symvers:
        if not args.baseline.is_file():
            errors.append(f"Baseline symvers not found: {args.baseline}")
        elif not args.symvers.is_file():
            errors.append(f"Built symvers not found: {args.symvers}")
        else:
            base = load_symvers(args.baseline)
            built = load_symvers(args.symvers)

            missing = sorted(s for s in base if s not in built)
            mismatched = sorted(s for s in base if s in built and built[s][0] != base[s][0])
            added = len(set(built) - set(base))

            if missing:
                sample = ", ".join(missing[:15])
                errors.append(f"Missing {len(missing)} baseline KMI symbol(s): {sample}")
            if mismatched:
                sample = ", ".join(
                    f"{s} (expected {base[s][0]}, got {built[s][0]})" for s in mismatched[:10]
                )
                errors.append(f"CRC mismatch on {len(mismatched)} KMI symbol(s): {sample}")

            abi_missing = check_abi_lists(args.kernel_dir, built)
            if abi_missing:
                errors.append(f"Missing ABI list symbol(s): {', '.join(abi_missing[:15])}")

            if not errors:
                print(
                    f"KMI check passed: {len(base)} baseline symbols matched "
                    f"(+{added} new symbols, 0 missing, 0 CRC mismatches)."
                )

    if errors:
        for err in errors:
            print(f"KMI CHECK FAILED: {err}", file=sys.stderr)
        return 1

    if args.skip_symvers:
        print("KMI header check passed (symvers check skipped).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
