#!/usr/bin/env python3
"""
Scan all bird photos in the Lightroom catalog and summarize camera body usage:
first use date, last use date, and total photo count per camera body.

Bird photos are identified as images tagged under the eBird taxonomy keyword
hierarchy (BIRD_ROOT) or with the "Bird" keyword.
"""

import argparse
import csv
import os
import sys

# Allow running directly from tools/ or repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.lrcat_utils import BIRD_ROOT, LRCAT_PATH, open_catalog


def fetch_bird_camera_summary(cursor, include_virtual_copies=False, published_only=False):
    """
    Query the Lightroom catalog for first use, last use, and photo count per camera body
    across all bird photos.

    Returns a list of dicts with keys:
      camera, photo_count, first_use, last_use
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
        COALESCE(NULLIF(TRIM(cm.value), ''), '(Unknown / No Camera)') AS camera_name,
        COUNT(DISTINCT i.id_local) AS photo_count,
        MIN(NULLIF(TRIM(i.captureTime), '')) AS first_use,
        MAX(NULLIF(TRIM(i.captureTime), '')) AS last_use
    FROM BirdImages b
    JOIN Adobe_images i ON b.id_local = i.id_local
    {published_join}
    LEFT JOIN AgHarvestedExifMetadata exif ON i.id_local = exif.image
    LEFT JOIN AgInternedExifCameraModel cm ON exif.cameraModelRef = cm.id_local
    WHERE 1=1
      {master_filter}
      {published_filter}
    GROUP BY camera_name
    ORDER BY first_use ASC, photo_count DESC;
    """

    cursor.execute(query, (BIRD_ROOT,))
    rows = []
    for camera_name, photo_count, first_use, last_use in cursor.fetchall():
        rows.append(
            {
                "camera": camera_name,
                "photo_count": photo_count,
                "first_use": first_use[:10] if first_use else "Unknown",
                "last_use": last_use[:10] if last_use else "Unknown",
            }
        )
    return rows


def sort_rows(rows, sort_by):
    if sort_by == "count":
        return sorted(rows, key=lambda r: (-r["photo_count"], r["first_use"], r["camera"].lower()))
    if sort_by == "last":
        return sorted(rows, key=lambda r: (r["last_use"], r["first_use"], r["camera"].lower()))
    if sort_by == "camera":
        return sorted(rows, key=lambda r: r["camera"].lower())
    # Default: first use date ascending
    return sorted(rows, key=lambda r: (r["first_use"], -r["photo_count"], r["camera"].lower()))


def print_table(rows):
    if not rows:
        print("No matching bird photos found.")
        return

    camera_width = max(len("Camera"), max(len(r["camera"]) for r in rows))
    header = f"{'Camera':<{camera_width}}  {'First Use':<10}  {'Last Use':<10}  {'Photos':>8}"
    divider = f"{'-' * camera_width}  {'-' * 10}  {'-' * 10}  {'-' * 8}"
    print(header)
    print(divider)

    total_photos = 0
    for r in rows:
        total_photos += r["photo_count"]
        print(
            f"{r['camera']:<{camera_width}}  {r['first_use']:<10}  {r['last_use']:<10}  {r['photo_count']:>8,}"
        )

    print(divider)
    print(f"{'Total (' + str(len(rows)) + ' cameras)':<{camera_width}}  {'':<10}  {'':<10}  {total_photos:>8,}")


def write_csv(rows, output_path):
    parent = os.path.dirname(os.path.abspath(output_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["camera", "first_use", "last_use", "photo_count"])
        writer.writeheader()
        writer.writerows(rows)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Summarize first use, last use, and total bird photos per camera body from the Lightroom catalog."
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
        help="Only include cameras with at least this many bird photos (default: 100)",
    )
    parser.add_argument(
        "--sort",
        choices=["first", "last", "count", "camera"],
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
        "--csv",
        dest="csv_path",
        help="Optional path to also export the summary as a CSV file",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    with open_catalog(src_path=args.catalog) as cursor:
        rows = fetch_bird_camera_summary(
            cursor,
            include_virtual_copies=args.include_virtual_copies,
            published_only=args.published_only,
        )

    filtered = [r for r in rows if r["photo_count"] >= args.min_photos]
    ordered = sort_rows(filtered, args.sort)
    print_table(ordered)

    if args.csv_path:
        write_csv(ordered, args.csv_path)
        print(f"\nSaved CSV to {args.csv_path}")


if __name__ == "__main__":
    main()
