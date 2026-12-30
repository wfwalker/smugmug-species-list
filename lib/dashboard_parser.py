import os
import re
import csv
import json


def find_latest_taxonomy_csv(taxonomy_dir):
    """Finds the latest eBird taxonomy CSV file in taxonomy_dir by 4-digit year.
    Returns (filepath, year_str), or (None, None) if none found."""
    if not os.path.exists(taxonomy_dir):
        return None, None

    candidates = []
    for filename in os.listdir(taxonomy_dir):
        if filename.lower().startswith("ebird_") and filename.lower().endswith(".csv"):
            match = re.search(r"v(20\d{2})", filename, re.IGNORECASE)
            year_num = int(match.group(1)) if match else 0
            candidates.append((year_num, filename))

    if not candidates:
        return None, None

    candidates.sort(key=lambda x: (x[0], x[1].lower()))
    latest_year, latest_filename = candidates[-1]
    year_str = str(latest_year) if latest_year else "latest"
    return os.path.join(taxonomy_dir, latest_filename), year_str


def get_row_ci(row, key):
    """Case-insensitive lookup in a csv.DictReader row."""
    if key in row:
        return row[key]
    key_lower = key.lower()
    if key_lower in row:
        return row[key_lower]
    key_upper = key.upper()
    if key_upper in row:
        return row[key_upper]
    for k, v in row.items():
        if k and k.lower() == key_lower:
            return v
    return None


def load_json_species(json_path):
    """Loads unique bird species common names from the photos-ebird-mybird.json file."""
    if not os.path.exists(json_path):
        print(f"⚠️ Warning: JSON file not found at {json_path}")
        return set()
        
    try:
        with open(json_path, mode='r', encoding='utf-8') as f:
            data = json.load(f)
            # Find unique common names from the list of photos
            return {item["Common Name"].strip() for item in data if "Common Name" in item}
    except Exception as e:
        print(f"⚠️ Error loading JSON file: {e}")
        return set()

def load_valid_taxonomy_names(taxonomy_path):
    """Loads all valid English common names from the eBird taxonomy CSV file."""
    valid_names = set()
    if not taxonomy_path or not os.path.exists(taxonomy_path):
        print(f"⚠️ Warning: Taxonomy file not found at {taxonomy_path}")
        return valid_names
        
    try:
        with open(taxonomy_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                com_name = get_row_ci(row, "PRIMARY_COM_NAME")
                if com_name:
                    valid_names.add(com_name.strip())
    except Exception as e:
        print(f"⚠️ Error parsing taxonomy CSV: {e}")
    return valid_names

def load_ebird_locations(csv_path):
    """Parses eBird CSV file and returns a dictionary of:
    (common_name_lower, date_str) -> set of locations (hotspots)"""
    ebird_locs = {}
    if not os.path.exists(csv_path):
        return ebird_locs
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Common Name")
                date = row.get("Date")
                loc = row.get("Location")
                if name and date and loc:
                    key = (name.lower().strip(), date.strip())
                    if key not in ebird_locs:
                        ebird_locs[key] = set()
                    ebird_locs[key].add(loc.strip())
    except Exception as e:
        print(f"⚠️ Error parsing eBird locations: {e}")
    return ebird_locs

def parse_ebird_sightings(csv_path):
    """Parses eBird CSV file and returns a set of unique common names seen."""
    if not os.path.exists(csv_path):
        print(f"⚠️ Warning: eBird CSV file not found at {csv_path}")
        return set()
        
    sightings = set()
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Common Name")
                if name:
                    sightings.add(name.strip())
    except Exception as e:
        print(f"⚠️ Error parsing eBird CSV: {e}")
    return sightings

def load_ebird_sightings_by_date(csv_path):
    """Parses eBird CSV file and returns a dictionary of:
    date_str (YYYY-MM-DD) -> set of species names logged
    """
    sightings = {}
    if not os.path.exists(csv_path):
        print(f"⚠️ Warning: eBird CSV file not found at {csv_path}")
        return sightings
        
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                date = row.get("Date")
                name = row.get("Common Name")
                if date and name:
                    d = date.strip()
                    if d not in sightings:
                        sightings[d] = set()
                    sightings[d].add(name.strip())
    except Exception as e:
        print(f"⚠️ Error parsing eBird CSV: {e}")
    return sightings

def parse_ebird_earliest_sightings(csv_path):
    """
    Parses eBird CSV file and returns a dictionary of:
    common_name -> { "date": YYYY-MM-DD, "location": location_name }
    containing the earliest sighting for each species.
    """
    sightings = {}
    if not os.path.exists(csv_path):
        print(f"⚠️ Error: eBird CSV file not found at: {csv_path}")
        return sightings
        
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Common Name")
                date_str = row.get("Date")
                location = row.get("Location", "Unknown Location")
                
                if not name or not date_str:
                    continue
                    
                name = name.strip()
                # Ignore general genus-level entries or hybrids
                if " sp." in name.lower() or "/" in name or "hybrid" in name.lower():
                    continue
                    
                # Keep the earliest sighting date
                if name not in sightings:
                    sightings[name] = {
                        "date": date_str.strip(),
                        "location": location.strip()
                    }
                else:
                    # Compare dates
                    existing_date = sightings[name]["date"]
                    if date_str < existing_date:
                        sightings[name] = {
                            "date": date_str.strip(),
                            "location": location.strip()
                        }
    except Exception as e:
        print(f"⚠️ Error parsing eBird CSV for earliest sightings: {e}")
    return sightings
