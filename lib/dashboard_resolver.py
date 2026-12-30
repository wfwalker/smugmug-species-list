import os
import csv
from lib.dashboard_parser import find_latest_taxonomy_csv, get_row_ci

SYNONYMS = {
    "northern yellow warbler": "yellow warbler",
    "hudsonian whimbrel": "whimbrel",
    "american gannet": "northern gannet",
    "common house-martin": "western house-martin",
    "gray-breasted wood-wren": "grey-breasted wood-wren",
    "american barn owl": "barn owl",
    "northern house wren": "house wren",
    "western whimbrel": "whimbrel",
    "white-headed stilt": "pied stilt",
    "american black oystercatcher": "black oystercatcher",
    "prairie willet": "willet",
    "saltmarsh willet": "willet",
    "eastern marsh wren": "marsh wren",
    "western marsh wren": "marsh wren",
    "greater crested tern": "great crested tern",
    "magellanic horned owl": "lesser horned owl",
    "oriental dollarbird": "dollarbird",
    "painted whitestart": "painted redstart",
    "slate-throated whitestart": "slate-throated redstart",
    "collared whitestart": "collared redstart",
    "spectacled whitestart": "spectacled redstart",
}

def normalize_name(name):
    """Helper to remove hyphens, double spaces, punctuation, convert grey->gray, and lowercase strings for match comparison."""
    name_clean = name.lower().replace("grey", "gray")
    return "".join(c for c in name_clean if c.isalnum())

def build_automatic_resolutions(taxonomy_dir):
    """Attempts to automatically resolve invalid names using spelling normalization,
    scientific name tracking, and species code split/lump detection against the latest taxonomy CSV."""
    latest_names = {}
    latest_sci_to_names = {}
    latest_code_to_names = {}
    normalized_latest = {}

    # 1. Load latest taxonomy CSV
    latest_path, latest_year = find_latest_taxonomy_csv(taxonomy_dir)
    latest_basename = os.path.basename(latest_path) if latest_path else None
    if latest_path and os.path.exists(latest_path):
        try:
            with open(latest_path, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    com_name = get_row_ci(row, "PRIMARY_COM_NAME")
                    sci_name = get_row_ci(row, "SCI_NAME")
                    code = get_row_ci(row, "SPECIES_CODE")
                    category = get_row_ci(row, "CATEGORY") or ""
                    if com_name and sci_name:
                        com_name = com_name.strip()
                        sci_name = sci_name.strip()
                        code = code.strip() if code else ""
                        latest_names[com_name] = {
                            "PRIMARY_COM_NAME": com_name,
                            "SCI_NAME": sci_name,
                            "SPECIES_CODE": code,
                            "CATEGORY": category.strip(),
                        }
                        normalized_latest[normalize_name(com_name)] = com_name
                        if sci_name not in latest_sci_to_names:
                            latest_sci_to_names[sci_name] = []
                        latest_sci_to_names[sci_name].append(com_name)
                        if code:
                            latest_code_to_names[code] = com_name
        except Exception as e:
            print(f"⚠️ Error reading {latest_year} taxonomy: {e}")

    # 2. Load historical taxonomy data from all older files in directory
    historical_names = {}
    if os.path.exists(taxonomy_dir):
        for filename in sorted(os.listdir(taxonomy_dir), reverse=True):
            if filename.lower().startswith("ebird_") and filename.lower().endswith(".csv") and filename != latest_basename:
                path = os.path.join(taxonomy_dir, filename)
                try:
                    with open(path, 'r', encoding='utf-8-sig') as f:
                        reader = csv.DictReader(f)
                        for row in reader:
                            com_name = get_row_ci(row, "PRIMARY_COM_NAME")
                            sci_name = get_row_ci(row, "SCI_NAME")
                            code = get_row_ci(row, "SPECIES_CODE")
                            if com_name:
                                com_name = com_name.strip()
                            if com_name and com_name not in latest_names and com_name not in historical_names:
                                historical_names[com_name] = {
                                    "sci_name": sci_name.strip() if sci_name else "",
                                    "species_code": code.strip() if code else ""
                                }
                except Exception:
                    pass

    # 3. Resolve each invalid name
    auto_recs = {}
    auto_splits = {}
    for name_clean, hist_info in historical_names.items():
        sci = hist_info["sci_name"]
        code = hist_info["species_code"]
        
        # Match by scientific name
        latest_matches = latest_sci_to_names.get(sci, [])
        if len(latest_matches) == 1:
            target = latest_matches[0]
            auto_recs[name_clean] = f' Recommended Action: Update to <strong>"{target}"</strong> (automatically matched via scientific name <em>{sci}</em>).'
            continue
        elif len(latest_matches) > 1:
            candidates_str = ", ".join(f'"{c}"' for c in sorted(latest_matches))
            auto_recs[name_clean] = f' Recommended Action: Split into one of <strong>{candidates_str}</strong> (taxonomic split of <em>{sci}</em>).'
            auto_splits[name_clean] = sorted(latest_matches)
            continue
            
        # Match by species code prefix / suffix split (e.g. categr -> Western Cattle-Egret / Eastern Cattle-Egret)
        if code:
            split_candidates = []
            for latest_name, row in latest_names.items():
                v_code = row.get("SPECIES_CODE", "")
                if v_code.startswith(code) and v_code != code and row.get("CATEGORY") == "species":
                    split_candidates.append(latest_name)
                    
            if len(split_candidates) == 1:
                target = split_candidates[0]
                auto_recs[name_clean] = f' Recommended Action: Update to <strong>"{target}"</strong> (automatically matched via species code <em>{code}</em>).'
                continue
            elif len(split_candidates) > 1:
                candidates_str = ", ".join(f'"{c}"' for c in sorted(split_candidates))
                auto_recs[name_clean] = f' Recommended Action: Split into one of <strong>{candidates_str}</strong> (taxonomic split of code <em>{code}</em>).'
                auto_splits[name_clean] = sorted(split_candidates)
                continue
                
            # Match by exact species code
            if code in latest_code_to_names:
                target = latest_code_to_names[code]
                auto_recs[name_clean] = f' Recommended Action: Update to <strong>"{target}"</strong> (automatically matched via species code <em>{code}</em>).'
                continue
                
    return auto_recs, auto_splits, normalized_latest
