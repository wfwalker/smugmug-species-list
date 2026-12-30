#!/usr/bin/env python3
import argparse
import csv
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.dashboard_parser import find_latest_taxonomy_csv, get_row_ci


def generate_keyword_lines(csv_path, version_label):
    """Generates Lightroom Classic hierarchical keyword import lines from an eBird taxonomy CSV."""
    lines = [f"[eBird taxonomy {version_label}]"]
    previous_family = None

    with open(csv_path, "r", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        for row in reader:
            category = (get_row_ci(row, "CATEGORY") or "").strip()
            if category != "species":
                continue

            family_raw = (get_row_ci(row, "FAMILY") or "").strip()
            com_name = (get_row_ci(row, "PRIMARY_COM_NAME") or "").strip()
            sci_name = (get_row_ci(row, "SCI_NAME") or "").strip()
            if not (family_raw and com_name and sci_name):
                continue

            # Format: "Struthionidae (Ostriches)" -> extract parenthesized English family name
            family_matches = re.findall(r"\((.*?)\)", family_raw)
            common_family_name = (
                family_matches[0].replace(",", "")
                if family_matches
                else family_raw.replace(",", "")
            )

            if family_raw != previous_family:
                lines.append("\t" + common_family_name)
                previous_family = family_raw

            lines.append("\t\t" + com_name)
            lines.append("\t\t\t{" + sci_name + "}")

    return lines


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    taxonomy_dir = os.path.join(repo_root, "taxonomy")
    default_csv, default_year = find_latest_taxonomy_csv(taxonomy_dir)

    parser = argparse.ArgumentParser(
        description="Generate a Lightroom Classic hierarchical keyword import file from the latest eBird taxonomy CSV."
    )
    parser.add_argument("--input", default=default_csv, help="Path to eBird taxonomy CSV (default: latest in taxonomy/)")
    parser.add_argument("--output", default=None, help="Output file path (default: ebird-vYYYY-keyword-list.txt in repo root)")
    parser.add_argument("--stdout", action="store_true", help="Print to stdout instead of writing a file")
    args = parser.parse_args()

    if not args.input or not os.path.exists(args.input):
        print(f"❌ Taxonomy CSV not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    match = re.search(r"v(20\d{2})", os.path.basename(args.input), re.IGNORECASE)
    year = match.group(1) if match else (default_year or "latest")
    version_label = f"v{year}" if year.isdigit() else year

    lines = generate_keyword_lines(args.input, version_label)
    content = "\n".join(lines) + "\n"

    if args.stdout:
        sys.stdout.write(content)
    else:
        out_path = args.output or os.path.join(repo_root, f"ebird-{version_label}-keyword-list.txt")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"✅ Generated Lightroom keyword list ({len(lines)} lines) from {os.path.basename(args.input)}:")
        print(f"   {out_path}")


if __name__ == "__main__":
    main()
