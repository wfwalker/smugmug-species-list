#!/usr/bin/env python3
"""
Exports all published SmugMug bird photos from Lightroom + SmugMug API
into ebird-mybird/server/data/photos.json (with live SmugMug Thumbnail/Large URLs and WebUri).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import json
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.dashboard_parser import find_latest_taxonomy_csv, get_row_ci
from lib.lrcat_utils import BIRD_ROOT, make_relative_url, open_catalog
from tools.update_on_this_date import load_credentials, make_signed_request

ON_THIS_DATE_ALBUM_KEY = "2r4Zpm"
SITE_URL = "https://www.birdwalker.com"
EBIRD_USER_NICKNAME = "billwalker"


def load_taxonomy_lookup(taxonomy_csv_path):
    """Returns dict mapping primary common name -> scientific name from the latest eBird taxonomy CSV."""
    com_to_sci = {}
    with open(taxonomy_csv_path, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            com = (get_row_ci(row, "PRIMARY_COM_NAME") or "").strip()
            sci = (get_row_ci(row, "SCI_NAME") or "").strip()
            if com and sci:
                com_to_sci[com] = sci
    return com_to_sci


def load_ebird_location_metadata(ebird_csv_path):
    """Builds lookup maps from ebird.csv to fill County and State/Province for photo locations."""
    by_loc_lower = {}
    by_species_date = {}
    if not os.path.exists(ebird_csv_path):
        return by_loc_lower, by_species_date

    with open(ebird_csv_path, "r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            loc = (row.get("Location") or "").strip()
            county = (row.get("County") or "").strip()
            state = (row.get("State/Province") or "").strip()
            com = (row.get("Common Name") or "").strip()
            date = (row.get("Date") or "").strip()
            if loc and loc.lower() not in by_loc_lower:
                by_loc_lower[loc.lower()] = {
                    "Location": loc,
                    "County": county,
                    "State/Province": state,
                }
            if com and date and loc:
                key = (com.lower(), date)
                by_species_date.setdefault(key, []).append({
                    "Location": loc,
                    "County": county,
                    "State/Province": state,
                })
    return by_loc_lower, by_species_date


def fetch_all_smugmug_image_urls(credentials):
    """
    Fetches live SmugMug Thumbnail (Medium/Small) and Lightbox (Large/XLarge) URLs
    plus WebUri for every image across all albums in the account.
    Returns dict: ImageKey -> { thumbUrl, photoUrl, webUri }.
    """
    albums = []
    start = 1
    while True:
        data = make_signed_request(
            "GET",
            f"https://api.smugmug.com/api/v2/user/{EBIRD_USER_NICKNAME}!albums",
            params={"count": "100", "start": str(start), "_filter": "Uri,AlbumKey,ImageCount,UrlPath"},
            credentials=credentials,
        )
        batch = data.get("Response", {}).get("Album", [])
        albums.extend(batch)
        pages = data.get("Response", {}).get("Pages", {})
        if not pages.get("NextPage"):
            break
        start += len(batch)

    active_albums = [
        a for a in albums
        if (a.get("ImageCount") or 0) > 0 and a.get("AlbumKey") != ON_THIS_DATE_ALBUM_KEY
    ]
    print(f"🌐 Fetching SmugMug image sizes across {len(active_albums)} albums...")

    def fetch_album_images(album):
        uri = album["Uri"]
        results = {}
        img_start = 1
        while True:
            resp = make_signed_request(
                "GET",
                f"https://api.smugmug.com{uri}!images",
                params={
                    "count": "100",
                    "start": str(img_start),
                    "_expand": "ImageSizes",
                    "_filter": "ImageKey,WebUri,ThumbnailUrl,Uris",
                    "_filteruri": "ImageSizes",
                },
                credentials=credentials,
            )
            imgs = resp.get("Response", {}).get("AlbumImage", [])
            expansions = resp.get("Expansions", {})
            for img in imgs:
                key = img.get("ImageKey")
                if not key:
                    continue
                sizes_uri = img.get("Uris", {}).get("ImageSizes", {}).get("Uri")
                sizes = (expansions.get(sizes_uri) or {}).get("ImageSizes") or {}
                thumb_url = (
                    sizes.get("MediumImageUrl")
                    or sizes.get("SmallImageUrl")
                    or sizes.get("ThumbImageUrl")
                    or img.get("ThumbnailUrl")
                    or ""
                )
                photo_url = (
                    sizes.get("LargeImageUrl")
                    or sizes.get("XLargeImageUrl")
                    or sizes.get("MediumImageUrl")
                    or thumb_url
                )
                web_uri = img.get("WebUri") or ""
                if web_uri.startswith("https://billwalker.smugmug.com"):
                    web_uri = SITE_URL + web_uri[len("https://billwalker.smugmug.com"):]
                results[key] = {
                    "thumbUrl": thumb_url,
                    "photoUrl": photo_url,
                    "webUri": web_uri,
                }
            pages = resp.get("Response", {}).get("Pages", {})
            if not pages.get("NextPage"):
                break
            img_start += len(imgs)
        return results

    image_map = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fetch_album_images, a): a for a in active_albums}
        for fut in as_completed(futures):
            try:
                batch_map = fut.result()
                for k, v in batch_map.items():
                    if k not in image_map or "/Bird-Families/" in v.get("webUri", ""):
                        image_map[k] = v
            except Exception as e:
                album = futures[fut]
                print(f"⚠️ Warning: failed fetching images for album {album.get('AlbumKey')}: {e}")

    print(f"✅ Retrieved live SmugMug URLs for {len(image_map)} unique images.")
    return image_map


def export_lightroom_photos(com_to_sci, by_loc_lower, by_species_date, image_map):
    """Queries Lightroom for all published SmugMug bird photos and merges live SmugMug URLs."""
    exported_photos = []

    with open_catalog() as cursor:
        query_photos = """
        SELECT
            i.id_local,
            f.baseName || '.' || f.extension AS Filename,
            i.captureTime AS CaptureTime,
            k.name AS SpeciesName,
            loc.value AS Location,
            city.value AS City,
            state.value AS State,
            country.value AS Country,
            rp.remoteId AS RemoteId,
            rp.url AS RemoteUrl
        FROM Adobe_images i
        JOIN AgLibraryFile f ON i.rootFile = f.id_local
        JOIN AgLibraryKeywordImage ki ON i.id_local = ki.image
        JOIN AgLibraryKeyword k ON ki.tag = k.id_local
        JOIN AgLibraryPublishedCollectionImage pci ON i.id_local = pci.image
        JOIN AgLibraryPublishedCollection child_coll ON pci.collection = child_coll.id_local
        JOIN AgLibraryPublishedCollection parent_coll ON child_coll.parent = parent_coll.id_local
        JOIN AgRemotePhoto rp ON i.id_local = rp.photo AND rp.collection = pci.collection
        LEFT JOIN AgHarvestedIptcMetadata iptc ON i.id_local = iptc.image
        LEFT JOIN AgInternedIptcLocation loc ON iptc.locationRef = loc.id_local
        LEFT JOIN AgInternedIptcCity city ON iptc.cityRef = city.id_local
        LEFT JOIN AgInternedIptcState state ON iptc.stateRef = state.id_local
        LEFT JOIN AgInternedIptcCountry country ON iptc.countryRef = country.id_local
        WHERE k.genealogy LIKE ?
          AND parent_coll.name LIKE '%SmugMug%'
          AND k.name NOT LIKE '{%'
          AND rp.remoteId LIKE '/image/%'
        ORDER BY i.captureTime DESC, i.id_local ASC;
        """
        cursor.execute(query_photos, (BIRD_ROOT,))
        rows = cursor.fetchall()

    dedup_entries = {}
    skipped_invalid_species = 0
    skipped_no_smugmug_url = 0

    def base_capture_stem(fname):
        stem = os.path.splitext(fname or "")[0]
        return re.sub(r"(-Enhanced-NR|-Edit(-\d+)?)+$", "", stem, flags=re.IGNORECASE).lower()

    def entry_priority(fname, uri):
        # Prefer edited/enhanced files over raw, and Bird-Families > Trips > Calendars > General
        is_edited = 1 if re.search(r"(-Enhanced-NR|-Edit)", fname or "", flags=re.IGNORECASE) else 0
        if "/Bird-Families/" in uri:
            uri_score = 3
        elif "/Trips/" in uri:
            uri_score = 2
        elif "/Calendars/" in uri:
            uri_score = 1
        else:
            uri_score = 0
        return (is_edited, uri_score)

    for (
        image_id,
        filename,
        capture_time,
        species_name,
        loc,
        city,
        state,
        country,
        remote_id,
        remote_url,
    ) in rows:
        species_name = (species_name or "").strip()
        if species_name not in com_to_sci:
            skipped_invalid_species += 1
            continue

        image_key = remote_id.split("/")[-1].strip()
        smug = image_map.get(image_key)
        if not smug or not smug.get("thumbUrl"):
            skipped_no_smugmug_url += 1
            continue

        date_str = capture_time[:10] if capture_time else ""
        if not date_str:
            continue

        raw_loc = (loc or "").strip()
        if raw_loc == "No Location":
            raw_loc = ""

        ebird_loc_info = None
        if raw_loc and raw_loc.lower() in by_loc_lower:
            ebird_loc_info = by_loc_lower[raw_loc.lower()]
        elif not raw_loc:
            matches = by_species_date.get((species_name.lower(), date_str), [])
            unique_locs = {m["Location"]: m for m in matches}
            if len(unique_locs) == 1:
                ebird_loc_info = next(iter(unique_locs.values()))

        final_location = ebird_loc_info["Location"] if ebird_loc_info else raw_loc
        final_county = ebird_loc_info["County"] if ebird_loc_info else ((city or "").strip() if city != "No City" else "")
        final_state = ebird_loc_info["State/Province"] if ebird_loc_info else (state or "").strip()

        web_uri = smug.get("webUri") or ""
        if not web_uri and remote_url:
            rel = make_relative_url(remote_url)
            web_uri = f"{SITE_URL}{rel}" if rel.startswith("/") else remote_url

        entry = {
            "Common Name": species_name,
            "Scientific Name": com_to_sci[species_name],
            "Date": date_str,
            "Location": final_location,
            "County": final_county,
            "State/Province": final_state,
            "Filename": filename,
            "ImageKey": image_key,
            "Thumbnail URL": smug["thumbUrl"],
            "Photo URL": smug["photoUrl"],
            "WebUri": web_uri,
        }

        # Deduplicate photos published to multiple SmugMug galleries or as RAW + Edit.tif pairs
        dedup_key = (species_name, date_str, base_capture_stem(filename))
        existing = dedup_entries.get(dedup_key)
        if existing is None or entry_priority(filename, web_uri) > entry_priority(existing["Filename"], existing["WebUri"]):
            dedup_entries[dedup_key] = entry

    exported_photos = list(dedup_entries.values())
    print(
        f"✅ Exported {len(exported_photos)} unique live SmugMug photos "
        f"(skipped {skipped_invalid_species} obsolete-taxonomy rows, {skipped_no_smugmug_url} without live SmugMug URLs)."
    )
    return exported_photos


def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ebird_mybird_data = os.path.abspath(
        os.path.join(repo_root, "..", "ebird-mybird", "server", "data")
    )

    parser = argparse.ArgumentParser(
        description="Export live SmugMug photos.json from Lightroom + SmugMug API for ebird-mybird."
    )
    parser.add_argument(
        "--photos-output",
        default=os.path.join(ebird_mybird_data, "photos.json"),
        help="Output path for SmugMug-backed photos.json",
    )
    args = parser.parse_args()

    os.chdir(repo_root)
    credentials = load_credentials()

    taxonomy_path, taxonomy_year = find_latest_taxonomy_csv(os.path.join(repo_root, "taxonomy"))
    print(f"📚 Using taxonomy v{taxonomy_year}: {os.path.basename(taxonomy_path)}")
    com_to_sci = load_taxonomy_lookup(taxonomy_path)

    ebird_csv_path = os.path.join(ebird_mybird_data, "ebird.csv")
    if not os.path.exists(ebird_csv_path):
        ebird_csv_path = os.path.join(repo_root, "ebird.csv")
    by_loc_lower, by_species_date = load_ebird_location_metadata(ebird_csv_path)

    image_map = fetch_all_smugmug_image_urls(credentials)

    print("📸 Querying Lightroom for published SmugMug photos...")
    exported_photos = export_lightroom_photos(
        com_to_sci, by_loc_lower, by_species_date, image_map
    )

    os.makedirs(os.path.dirname(args.photos_output), exist_ok=True)
    with open(args.photos_output, "w", encoding="utf-8") as f:
        json.dump(exported_photos, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"🎉 Wrote {args.photos_output}")


if __name__ == "__main__":
    main()
