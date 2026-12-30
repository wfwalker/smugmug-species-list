# Taxonomy mapping rules (2024 -> 2025 -> 2026) based on personal eBird taxonomy reports
RENAME_MAPS = {
    # 2024 -> 2025 & legacy cleanup rules
    "Squirrel Cuckoo": "Common Squirrel-Cuckoo",
    "Elegant Trogon": "Coppery-tailed Trogon",
    "Collared Aracari": "Pale-mandibled Aracari",
    "Gray-hooded Bush Tanager": "Pink-billed Cnemoscopus",
    "Gartered Trogon": "Gartered Violaceous Trogon",
    "Guianan Trogon": "Guianan Violaceous Trogon",
    "Northern Black-throated Trogon": "Graceful Black-throated Trogon",
    "Eurasian Hoopoe": "Common Hoopoe",
    "Cherrie's Tanager": "Scarlet-rumped Tanager",
    "Passerini's Tanager": "Scarlet-rumped Tanager",
    "Mealy Parrot": "Mealy Amazon",
    "Greenfinch": "European Greenfinch",
    "Violaeous Trogon": "Violaceous Trogon",
    "White-crested Elania": "White-crested Elaenia",
    "Safron-crowned Tanager": "Saffron-crowned Tanager",
    "Barn Swalliow": "Barn Swallow",
    "Broadbilled Hummingbird": "Broad-billed Hummingbird",
    "Ochreaceous Pewee": "Ochraceous Pewee",
    "Great Tinnamou": "Great Tinamou",
    "Slated-colored Junco": "Slate-colored Junco",
    "Common House-Martin": "Western House-Martin",
    "House Martin": "Western House-Martin",
    "Common Whitethroat": "Greater Whitethroat",
    "Sooty-capped Bush-Tanager": "Sooty-capped Chlorospingus",
    "Grey-headed Tanager": "Gray-headed Tanager",
    "Yellow-billed Tropicbird": "White-tailed Tropicbird",
    "Red-crowned Parrot": "Red-crowned Amazon",
    "Glistening Green Tanager": "Glistening-green Tanager",
    "Tāiko": "Magenta Petrel",
    "Tūī": "Tui",
    "Western Mockingbird": "Northern Mockingbird",
    "Plumbeous Sierra-finch": "Plumbeous Sierra Finch",
    "Grey-throated Leaftosser": "Gray-throated Leaftosser",
    "Greater Sage Grouse": "Greater Sage-Grouse",
    "Hoffman's Woodpecker": "Hoffmann's Woodpecker",
    "Mangrove Warbler": "Mangrove Yellow Warbler",
    "Northern Gallinule": "Common Gallinule",
    "Band-tailed Gull": "Belcher's Gull",
    # 2025 -> 2026 rules (from personal Cornell taxonomy report)
    "Great Crested Tern": "Greater Crested Tern",
    "Lesser Horned Owl": "Magellanic Horned Owl",
    "Dollarbird": "Oriental Dollarbird",
    "Antipodes Parakeet": "Antipodes Kakariki",
    "Red-crowned Parakeet": "Red-crowned Kakariki",
    "Reischek's Parakeet": "Reischek's Kakariki",
    "Chatham Islands Parakeet": "Chatham Islands Kakariki",
    "Malaysian Pied-Fantail": "Sunda Pied-Fantail",
    "Painted Redstart": "Painted Whitestart",
    "Slate-throated Redstart": "Slate-throated Whitestart",
    "Collared Redstart": "Collared Whitestart",
    "Spectacled Redstart": "Spectacled Whitestart",
    "Giant Hummingbird": "Northern Giant-Hummingbird",
    "White-necked Thrush": "Gray-flanked Thrush",
    "Masked Flowerpiercer": "Warbling Masked Flowerpiercer",
}

SPLIT_MAPS = {
    # 2024 -> 2025 & legacy splits
    "Whimbrel": ["Hudsonian Whimbrel", "Eurasian Whimbrel"],
    "Southern Rockhopper Penguin": ["Eastern Rockhopper Penguin", "Western Rockhopper Penguin"],
    "Striated Heron": ["Lava Heron", "Little Heron", "Striated Heron"],
    "Warbling Vireo": ["Eastern Warbling Vireo", "Western Warbling Vireo"],
    "Yellow Warbler": ["Mangrove Yellow Warbler", "Northern Yellow Warbler"],
    "Rockhopper Penguin": ["Western Rockhopper Penguin", "Eastern Rockhopper Penguin", "Moseley's Rockhopper Penguin"],
    "Immaculate Antbird": ["Zeledon's Antbird", "Blue-lored Antbird"],
    "Common Moorhen": ["Common Gallinule", "Eurasian Moorhen"],
    # 2025 -> 2026 splits (from personal Cornell taxonomy report)
    "Willet": ["Prairie Willet", "Saltmarsh Willet"],
    "Marsh Wren": ["Eastern Marsh Wren", "Western Marsh Wren"],
    "Southern Beardless-Tyrannulet": [
        "Pacific Beardless-Tyrannulet",
        "Panama Beardless-Tyrannulet",
        "Venezuelan Beardless-Tyrannulet",
    ],
}

LUMP_MAPS = {
    # 2024 -> 2025 lumps
    "Antarctic Shag": "Imperial Cormorant",
    "Macquarie Shag": "Imperial Cormorant",
    "South Georgia Shag": "Imperial Cormorant",
    # 2025 -> 2026 lumps (from personal Cornell taxonomy report)
    "House Swift": "Little Swift",
}

# Case-insensitive maps for lookup safety
RENAME_MAPS_LOWER = {k.lower(): (k, v) for k, v in RENAME_MAPS.items()}
SPLIT_MAPS_LOWER = {k.lower(): (k, v) for k, v in SPLIT_MAPS.items()}
LUMP_MAPS_LOWER = {k.lower(): (k, v) for k, v in LUMP_MAPS.items()}
