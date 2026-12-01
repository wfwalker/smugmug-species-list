import unittest
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generators.alphabetical import generate_html_content as gen_alpha
from generators.taxonomic import generate_html_content as gen_tax
from generators.chronological import generate_html_content as gen_chrono
from generators.growth_chart import process_timeline, build_html as gen_growth_html, build_svg as gen_growth_svg

class TestGenerators(unittest.TestCase):
    def setUp(self):
        # Determine root directory containing templates
        self.root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def test_alphabetical_generator(self):
        results = [
            ("American Robin", 2, "https://billwalker.smugmug.com/robin"),
            ("Graceful Black-throated Trogon", 2, "https://billwalker.smugmug.com/trogon"),
            ("House Wren", 1, "https://billwalker.smugmug.com/wren")
        ]
        html = gen_alpha(results, root_dir=self.root_dir)
        self.assertIn("Bill's Photo Life List", html)
        self.assertIn("American Robin", html)
        self.assertIn("Graceful Black-throated Trogon", html)
        self.assertIn("House Wren", html)
        # 1 photo of House Wren should have direct relative link
        self.assertIn("/wren", html)
        # 2 photos should have keyword links with hyphens stripped
        self.assertIn("/keyword/American%20Robin", html)
        self.assertIn("/keyword/Graceful%20Blackthroated%20Trogon", html)

    def test_taxonomic_generator(self):
        results = [
            ("Turdidae", "American Robin", 1, "https://billwalker.smugmug.com/robin"),
            ("Troglodytidae", "House Wren", 2, "https://billwalker.smugmug.com/wren"),
            ("Trogonidae", "Graceful Black-throated Trogon", 2, "https://billwalker.smugmug.com/trogon")
        ]
        html = gen_tax(results, [], root_dir=self.root_dir)
        self.assertIn("Bill's Taxonomic Photo Life List", html)
        self.assertIn("Turdidae", html)
        self.assertIn("Troglodytidae", html)
        self.assertIn("American Robin", html)
        self.assertIn("/robin", html)
        self.assertIn("/keyword/House%20Wren", html)
        self.assertIn("/keyword/Graceful%20Blackthroated%20Trogon", html)

    def test_chronological_generator(self):
        chrono_data = {
            "2026": [
                {
                    "name": "House Wren",
                    "ebird_date": "2026-05-12",
                    "ebird_location": "My Yard",
                    "photo": {
                        "name": "House Wren",
                        "date": "2026-05-12",
                        "location": "My Yard",
                        "url": "https://billwalker.smugmug.com/wren",
                        "photo_count": 1
                    }
                },
                {
                    "name": "Graceful Black-throated Trogon",
                    "ebird_date": "2026-05-15",
                    "ebird_location": "City Park",
                    "photo": {
                        "name": "Graceful Black-throated Trogon",
                        "date": "2026-05-15",
                        "location": "City Park",
                        "url": "https://billwalker.smugmug.com/trogon",
                        "photo_count": 3
                    }
                }
            ]
        }
        html = gen_chrono(chrono_data, 2, root_dir=self.root_dir)
        self.assertIn("Bill's Chronological Photo Life List", html)
        self.assertIn("2026", html)
        self.assertIn("House Wren", html)
        self.assertIn("/wren", html)
        self.assertIn("Graceful Black-throated Trogon", html)
        self.assertIn("/keyword/Graceful%20Blackthroated%20Trogon", html)
        
        # Verify correct CSS classes and structure are generated (not the card grid structure)
        self.assertIn(".timeline-table", html)
        self.assertIn(".table-row", html)
        self.assertIn(".table-cell", html)
        self.assertIn(".date-cell", html)
        self.assertIn("(2 species)", html)

    def test_growth_chart_generator(self):
        species_list = [
            {
                "name": "House Wren",
                "date": "2026-05-12",
                "location": "My Yard",
                "url": "https://billwalker.smugmug.com/wren",
                "photo_count": 1
            }
        ]
        summary, timeline = process_timeline(species_list)
        self.assertEqual(summary["total_species"], 1)
        self.assertEqual(len(timeline), 1)
        self.assertEqual(timeline[0]["month"], "2026-05")
        
        html = gen_growth_html(summary, timeline)
        self.assertIn("Photographic Species Life List Growth", html)
        self.assertIn("House Wren", html)
        self.assertIn('encodeURIComponent(name.replace(/-/g, ""))', html)
        self.assertIn('encodeURIComponent(m.species.replace(/-/g, ""))', html)
        self.assertIn('<strong><a href="https://www.birdwalker.com/keyword/${url_name}" target="_blank">${m.species}</a></strong>', html)
        self.assertIn("https://www.birdwalker.com/keyword/${url_name}", html)
        self.assertNotIn("/search/?q=", html)
        
        svg = gen_growth_svg(summary, timeline)
        self.assertIn("Photographic Species Life List Growth", svg)
        self.assertIn("Total: 1 Species", svg)
