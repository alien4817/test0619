from __future__ import annotations

import argparse
import csv
import hashlib
import os
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

try:
    from send2trash import send2trash
except ImportError:
    send2trash = None


def file_hash(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Return the SHA256 hash of a file."""
    sha256 = hashlib.sha256()
    with path.open("rb") as file_obj:
        while True:
            chunk = file_obj.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


def collect_files(root: Path) -> List[Path]:
    """Collect all regular files under the target folder."""
    files: List[Path] = []
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            path = Path(dirpath) / name
            if path.is_file():
                files.append(path)
    return files


def group_by_size(files: List[Path]) -> Dict[int, List[Path]]:
    """Group files by file size to reduce hashing work."""
    size_map: Dict[int, List[Path]] = defaultdict(list)
    for file_path in files:
        try:
            size_map[file_path.stat().st_size].append(file_path)
        except OSError:
            print(f"[warning] Unable to read file size: {file_path}")
    return size_map


def has_chinese_filename(path: Path) -> bool:
    """Return True if the filename contains CJK Unified Ideographs."""
    return any("\u4e00" <= char <= "\u9fff" for char in path.name)


def sort_duplicate_group(paths: List[Path]) -> List[Path]:
    """Sort duplicates so files with Chinese filenames are kept first."""
    return sorted(paths, key=lambda path: (not has_chinese_filename(path), str(path)))


def find_duplicates(root: Path) -> List[List[Path]]:
    """Find duplicate files under a folder based on file content."""
    all_files = collect_files(root)
    size_map = group_by_size(all_files)
    duplicate_groups: List[List[Path]] = []

    for same_size_files in size_map.values():
        if len(same_size_files) < 2:
            continue

        hash_map: Dict[str, List[Path]] = defaultdict(list)
        for file_path in same_size_files:
            try:
                file_digest = file_hash(file_path)
                hash_map[file_digest].append(file_path)
            except OSError as exc:
                print(f"[warning] Failed to hash file: {file_path} | {exc}")

        for same_hash_files in hash_map.values():
            if len(same_hash_files) > 1:
                duplicate_groups.append(sort_duplicate_group(same_hash_files))

    return duplicate_groups


def export_csv(groups: List[List[Path]], output_csv: Path) -> None:
    """Export duplicate groups to a CSV report."""
    with output_csv.open("w", newline="", encoding="utf-8-sig") as file_obj:
        writer = csv.writer(file_obj)
        writer.writerow(["group_id", "keep", "file_path", "size_bytes"])

        for group_id, group in enumerate(groups, start=1):
            for index, path in enumerate(group):
                try:
                    size = path.stat().st_size
                except OSError:
                    size = ""
                writer.writerow([group_id, "Y" if index == 0 else "N", str(path), size])


def print_summary(groups: List[List[Path]]) -> None:
    """Print a summary of duplicate files."""
    if not groups:
        print("No duplicate files were found.")
        return

    total_duplicates = sum(len(group) - 1 for group in groups)
    total_wasted_bytes = 0

    print("=" * 80)
    print(f"Found {len(groups)} duplicate groups")
    print(f"Duplicate files that can be cleaned up: {total_duplicates}")
    print("=" * 80)

    for group_id, group in enumerate(groups, start=1):
        try:
            size = group[0].stat().st_size
        except OSError:
            size = 0

        total_wasted_bytes += size * (len(group) - 1)

        print(f"\n[Group {group_id}] {len(group)} files | size per file: {size:,} bytes")
        for index, path in enumerate(group):
            mark = "[keep]" if index == 0 else "[duplicate]"
            print(f"  {mark} {path}")

    print("\n" + "=" * 80)
    print(f"Estimated reclaimable space: {total_wasted_bytes / (1024 ** 3):.2f} GB")
    print("=" * 80)


def move_duplicates_to_trash(groups: List[List[Path]]) -> Tuple[int, int]:
    """Move duplicate files to the recycle bin, keeping the first file in each group."""
    if send2trash is None:
        raise RuntimeError("send2trash is not installed. Run: pip install send2trash")

    success = 0
    failed = 0

    for group in groups:
        for path in group[1:]:
            try:
                send2trash(str(path))
                print(f"[trashed] {path}")
                success += 1
            except Exception as exc:
                print(f"[failed] {path} | {exc}")
                failed += 1

    return success, failed


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scan a folder, find duplicate files by content, and optionally move duplicates to the recycle bin."
    )
    parser.add_argument("folder", help="Folder to scan")
    parser.add_argument(
        "--csv",
        default="duplicate_report.csv",
        help="Output CSV file path (default: duplicate_report.csv)",
    )
    parser.add_argument(
        "--trash",
        action="store_true",
        help="Move duplicate files to recycle bin after confirmation (keeps the first file in each group)",
    )

    args = parser.parse_args()

    root = Path(args.folder).expanduser().resolve()
    output_csv = Path(args.csv).expanduser().resolve()

    if not root.exists() or not root.is_dir():
        print(f"Target folder does not exist or is not a directory: {root}")
        return

    print(f"Scanning: {root}")
    groups = find_duplicates(root)

    print_summary(groups)
    export_csv(groups, output_csv)
    print(f"\nCSV report saved to: {output_csv}")

    if args.trash and groups:
        confirm = input("\nType yes to move duplicate files to the recycle bin: ").strip().lower()
        if confirm == "yes":
            try:
                success, failed = move_duplicates_to_trash(groups)
                print(f"\nCompleted. Success: {success}, Failed: {failed}")
            except RuntimeError as exc:
                print(str(exc))
        else:
            print("Trash operation cancelled.")


if __name__ == "__main__":
    main()
