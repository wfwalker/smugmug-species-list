import os
import sys
import unittest
from datetime import datetime
from unittest.mock import patch

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.update_on_this_date import (
    format_album_description,
    format_album_name,
    get_date_range,
    search_nodes_for_album,
    update_album_metadata,
)


class TestUpdateOnThisDate(unittest.TestCase):
    def test_get_date_range_mid_month(self):
        ref = datetime(2026, 12, 16)
        start, end, target_dates = get_date_range(ref)
        self.assertEqual(start, datetime(2026, 12, 11))
        self.assertEqual(end, datetime(2026, 12, 21))
        self.assertEqual(len(target_dates), 11)
        self.assertEqual(target_dates[0], "12-11")
        self.assertEqual(target_dates[-1], "12-21")

    def test_format_album_name_same_month(self):
        start, end, _ = get_date_range(datetime(2026, 12, 16))
        name = format_album_name(start, end)
        self.assertEqual(name, "On This Date (Dec 11 – Dec 21)")

    def test_format_album_name_cross_year_single_digit_day(self):
        start, end, _ = get_date_range(datetime(2026, 12, 29))
        name = format_album_name(start, end)
        self.assertEqual(name, "On This Date (Dec 24 – Jan 3)")

    def test_format_album_description_same_month(self):
        start, end, _ = get_date_range(datetime(2026, 12, 16))
        desc = format_album_description(start, end)
        self.assertEqual(
            desc,
            "Photos taken between December 11 and December 21 across all years",
        )

    def test_format_album_description_cross_year_single_digit_day(self):
        start, end, _ = get_date_range(datetime(2026, 12, 29))
        desc = format_album_description(start, end)
        self.assertEqual(
            desc,
            "Photos taken between December 24 and January 3 across all years",
        )

    @patch("tools.update_on_this_date.make_signed_request")
    def test_search_nodes_matches_updated_name_and_url_name(self, mock_request):
        mock_request.return_value = {
            "Response": {
                "Node": [
                    {
                        "Type": "Album",
                        "Name": "On This Date (Dec 24 – Jan 3)",
                        "UrlName": "On-This-Date",
                        "NodeID": "t2bQtr",
                        "Uris": {"Album": {"Uri": "/api/v2/album/2r4Zpm"}},
                    }
                ]
            }
        }
        result = search_nodes_for_album(
            "fmTr2T", "On This Date", {}, url_name="On-This-Date"
        )
        self.assertEqual(
            result,
            {
                "Name": "On This Date (Dec 24 – Jan 3)",
                "NodeID": "t2bQtr",
                "AlbumUri": "/api/v2/album/2r4Zpm",
            },
        )

    @patch("tools.update_on_this_date.make_signed_request")
    def test_update_album_metadata_calls_patch(self, mock_request):
        creds = {
            "consumer_key": "k",
            "consumer_secret": "s",
            "token": "t",
            "token_secret": "ts",
        }
        name = "On This Date (Dec 24 – Jan 3)"
        desc = "Photos taken between December 24 and January 3 across all years"
        result = update_album_metadata("/api/v2/album/ABC123", name, desc, creds)
        self.assertTrue(result)
        mock_request.assert_called_once_with(
            "PATCH",
            "https://api.smugmug.com/api/v2/album/ABC123",
            body={"Name": name, "Description": desc},
            credentials=creds,
        )


if __name__ == "__main__":
    unittest.main()
