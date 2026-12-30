#!/usr/bin/env python3
"""
Scan all bird photos in the Lightroom catalog and summarize lens usage:
first use date, last use date, and total photo count per lens.

Bird photos are identified as images tagged under the eBird taxonomy keyword
hierarchy (BIRD_ROOT) or with the "Bird" keyword.
"""

import argparse
import csv
import os
import re
import sys

# Allow running directly from tools/ or repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.lrcat_utils import BIRD_ROOT, LRCAT_PATH, open_catalog

# Strip teleconverter suffixes like " +1.4x", " +2.0x", " +1.4x III", " +2x III"
TELECONVERTER_RE = re.compile(r"\s*\+\s*(?:1\.4|2(?:\.0)?)x(?:\s+(?:II|III))?$", re.IGNORECASE)

# Map early/generic EXIF lens strings (e.g. from Digital Rebel / 20D) to their canonical lens names
EARLY_EXIF_LENS_MAP = {
    "17.0-40.0 mm": "EF17-40mm f/4L USM",
    "24.0-105.0 mm": "EF24-105mm f/4L IS USM",
    "70.0-200.0 mm": "EF70-200mm f/4L USM",
    "98.0-280.0 mm": "EF70-200mm f/4L USM",  # 70-200mm f/4L + 1.4x TC on EOS 20D
    "300.0 mm": "EF300mm f/4L IS USM",
    "500.0 mm": "EF500mm f/4L IS USM",
    "24576mm": "EF500mm f/4L IS USM",  # EOS-1D Mark III + 1.4x TC EXIF glitch (700mm f/5.6)
    "600.0 mm": "EF600mm f/4L IS II USM",
}


def normalize_lens_name(lens_name):
    """Strip teleconverter suffixes and merge early EXIF names into canonical lens names."""
    cleaned = TELECONVERTER_RE.sub("", lens_name.strip())
    return EARLY_EXIF_LENS_MAP.get(cleaned, cleaned)


def merge_lens_rows(rows):
    """Combine rows that normalize to the same canonical lens name."""
    merged = {}
    for row in rows:
        canonical = normalize_lens_name(row["lens"])
        entry = merged.get(canonical)
        if entry is None:
            merged[canonical] = {
                "lens": canonical,
                "photo_count": row["photo_count"],
                "first_use": row["first_use"],
                "last_use": row["last_use"],
            }
        else:
            entry["photo_count"] += row["photo_count"]
            if row["first_use"] != "Unknown":
                if entry["first_use"] == "Unknown" or row["first_use"] < entry["first_use"]:
                    entry["first_use"] = row["first_use"]
            if row["last_use"] != "Unknown":
                if entry["last_use"] == "Unknown" or row["last_use"] > entry["last_use"]:
                    entry["last_use"] = row["last_use"]
    return list(merged.values())


def fetch_bird_lens_summary(cursor, include_virtual_copies=False, published_only=False):
    """
    Query the Lightroom catalog for first use, last use, and photo count per lens
    across all bird photos.

    Returns a list of dicts with keys:
      lens, photo_count, first_use, last_use
    """
    master_filter = "" if include_virtual_copies else "AND i.masterImage IS NULL"
    published_join = ""
    published_filter = ""
    if published_only:
        published_join = """
        JOIN AgLibraryPublishedCollectionImage pci ON i.id_local = pci.image
        JOIN AgLibraryPublishedCollection child_coll ON pci.collection = child_coll.id_local
        JOIN AgLibraryPublishedCollection parent_coll ON child_coll.parent = parent_coll.id_local
        """
        published_filter = "AND parent_coll.name LIKE '%SmugMug%'"

    query = f"""
    WITH BirdImages AS (
        SELECT DISTINCT ki.image AS id_local
        FROM AgLibraryKeyword k
        JOIN AgLibraryKeywordImage ki ON k.id_local = ki.tag
        WHERE k.genealogy LIKE ?
           OR LOWER(k.name) = 'bird'
    )
    SELECT
        COALESCE(NULLIF(TRIM(l.value), ''), '(Unknown / No Lens)') AS lens_name,
        COUNT(DISTINCT i.id_local) AS photo_count,
        MIN(NULLIF(TRIM(i.captureTime), '')) AS first_use,
        MAX(NULLIF(TRIM(i.captureTime), '')) AS last_use
    FROM BirdImages b
    JOIN Adobe_images i ON b.id_local = i.id_local
    {published_join}
    LEFT JOIN AgHarvestedExifMetadata exif ON i.id_local = exif.image
    LEFT JOIN AgInternedExifLens l ON exif.lensRef = l.id_local
    WHERE 1=1
      {master_filter}
      {published_filter}
    GROUP BY lens_name
    ORDER BY first_use ASC, photo_count DESC;
    """

    cursor.execute(query, (BIRD_ROOT,))
    rows = []
    for lens_name, photo_count, first_use, last_use in cursor.fetchall():
        rows.append(
            {
                "lens": lens_name,
                "photo_count": photo_count,
                "first_use": first_use[:10] if first_use else "Unknown",
                "last_use": last_use[:10] if last_use else "Unknown",
            }
        )
    return rows


def sort_rows(rows, sort_by):
    if sort_by == "count":
        return sorted(rows, key=lambda r: (-r["photo_count"], r["first_use"], r["lens"].lower()))
    if sort_by == "last":
        return sorted(rows, key=lambda r: (r["last_use"], r["first_use"], r["lens"].lower()))
    if sort_by == "lens":
        return sorted(rows, key=lambda r: r["lens"].lower())
    # Default: first use date ascending
    return sorted(rows, key=lambda r: (r["first_use"], -r["photo_count"], r["lens"].lower()))


def print_table(rows):
    if not rows:
        print("No matching bird photos found.")
        return

    lens_width = max(len("Lens"), max(len(r["lens"]) for r in rows))
    header = f"{'Lens':<{lens_width}}  {'First Use':<10}  {'Last Use':<10}  {'Photos':>8}"
    divider = f"{'-' * lens_width}  {'-' * 10}  {'-' * 10}  {'-' * 8}"
    print(header)
    print(divider)

    total_photos = 0
    for r in rows:
        total_photos += r["photo_count"]
        print(
            f"{r['lens']:<{lens_width}}  {r['first_use']:<10}  {r['last_use']:<10}  {r['photo_count']:>8,}"
        )

    print(divider)
    print(f"{'Total (' + str(len(rows)) + ' lenses)':<{lens_width}}  {'':<10}  {'':<10}  {total_photos:>8,}")


def write_csv(rows, output_path):
    parent = os.path.dirname(os.path.abspath(output_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["lens", "first_use", "last_use", "photo_count"])
        writer.writeheader()
        writer.writerows(rows)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Summarize first use, last use, and total bird photos per lens from the Lightroom catalog."
    )
    parser.add_argument(
        "--catalog",
        default=LRCAT_PATH,
        help=f"Path to Lightroom .lrcat catalog (default: {LRCAT_PATH})",
    )
    parser.add_argument(
        "--min-photos",
        type=int,
        default=100,
        help="Only include lenses with at least this many bird photos (default: 100)",
    )
    parser.add_argument(
        "--sort",
        choices=["first", "last", "count", "lens"],
        default="first",
        help="Sort order for output rows (default: first)",
    )
    parser.add_argument(
        "--include-virtual-copies",
        action="store_true",
        help="Include Lightroom virtual copies in counts (excluded by default)",
    )
    parser.add_argument(
        "--published-only",
        action="store_true",
        help="Only include bird photos published to SmugMug",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Keep raw EXIF lens names without merging early EXIF names or stripping teleconverters",
    )
    parser.add_argument(
        "--csv",
        dest="csv_path",
        help="Optional path to also export the summary as a CSV file",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    with open_catalog(src_path=args.catalog) as cursor:
        rows = fetch_bird_lens_summary(
            cursor,
            include_virtual_copies=args.include_virtual_copies,
            published_only=args.published_only,
        )

    if not args.raw:
        rows = merge_lens_rows(rows)

    filtered = [r for r in rows if r["photo_count"] >= args.min_photos]
    ordered = sort_rows(filtered, args.sort)
    print_table(ordered)

    if args.csv_path:
        write_csv(ordered, args.csv_path)
        print(f"\nSaved CSV to {args.csv_path}")


if __name__ == "__main__":
    main()
