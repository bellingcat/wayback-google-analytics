import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import aiohttp

from wayback_google_analytics.async_utils import (
    get_codes_from_single_timestamp,
    get_codes_from_snapshots,
    get_snapshot_timestamps,
    DEFAULT_HEADERS,
)
from wayback_google_analytics.scraper import process_url


class AsyncUtilsTestCase(unittest.IsolatedAsyncioTestCase):
    """Tests for async_utils.py and non-deadlocking semaphore behavior."""

    @patch("aiohttp.ClientSession.get")
    async def test_get_snapshot_timestamps(self, mock_get):
        """Does get_snapshot_timestamps return correct, formatted timestamps?"""
        mock_response = MagicMock()
        mock_response.text = AsyncMock(
            return_value=(
                "20120101000000\n20130102000000\n20140103000000\n"
                "20150104000000\n20160105000000\n20170106000000\n"
                "20180107000000\n20190108000000\n20200109000000\n20210110000000"
            )
        )
        mock_get.return_value.__aenter__.return_value = mock_response

        async with aiohttp.ClientSession() as session:
            result = await get_snapshot_timestamps(
                session=session,
                url="https://www.someurl.com",
                start_date="20120101000000",
                end_date="20210102000000",
                frequency=4,
                limit=10,
            )

        expected_timestamp_list = [
            "20120101000000",
            "20130102000000",
            "20140103000000",
            "20150104000000",
            "20160105000000",
            "20170106000000",
            "20180107000000",
            "20190108000000",
            "20200109000000",
            "20210110000000",
        ]
        self.assertEqual(result, expected_timestamp_list)

        expected_CDX_url = (
            "http://web.archive.org/cdx/search/cdx?url=https://www.someurl.com"
            "&matchType=domain&filter=statuscode:200&fl=timestamp&output=JSON"
            "&collapse=timestamp:4&limit=10&from=20120101000000&to=20210102000000"
        )
        mock_get.assert_called_with(expected_CDX_url, headers=DEFAULT_HEADERS)

    @patch("aiohttp.ClientSession.get")
    @patch("wayback_google_analytics.async_utils.get_UA_code")
    @patch("wayback_google_analytics.async_utils.get_GA_code")
    @patch("wayback_google_analytics.async_utils.get_GTM_code")
    async def test_get_codes_from_single_timestamp(
        self, mock_GTM, mock_GA, mock_UA, mock_get
    ):
        """Does get_codes_from_single_timestamp return correct codes from a single archive.org snapshot?"""
        mock_response = MagicMock()
        mock_response.text = AsyncMock(return_value="<html> ... fake data ... </html>")
        mock_get.return_value.__aenter__.return_value = mock_response

        mock_UA.return_value = ["UA-12345678-1"]
        mock_GA.return_value = ["G-FYS9M99JS7"]
        mock_GTM.return_value = ["GTM-5LK5XV6"]

        results = {
            "UA_codes": {},
            "GA_codes": {},
            "GTM_codes": {},
        }

        async with aiohttp.ClientSession() as session:
            await get_codes_from_single_timestamp(
                session=session,
                timestamp="20120101000000",
                base_url="https://web.archive.org/web/{timestamp}/https://www.someurl.com",
                results=results,
            )

        self.assertIn("UA-12345678-1", results["UA_codes"])
        self.assertIn("G-FYS9M99JS7", results["GA_codes"])
        self.assertIn("GTM-5LK5XV6", results["GTM_codes"])

        expected_url = (
            "https://web.archive.org/web/20120101000000/https://www.someurl.com"
        )
        mock_get.assert_called_with(expected_url, headers=DEFAULT_HEADERS)

    async def test_get_codes_from_snapshots(self):
        """Does get_codes_from_snapshots run once for each timestamp provided?"""
        for timestamps in (
            [
                "20120101000000",
                "20130102000000",
                "20140103000000",
                "20150104000000",
                "20160105000000",
                "20170106000000",
                "20180107000000",
                "20190108000000",
                "20200109000000",
                "20210110000000",
            ],
            ["20120101000000", "20130102000000", "20140103000000"],
            [],
        ):
            mock_single = AsyncMock()
            with patch(
                "wayback_google_analytics.async_utils.get_codes_from_single_timestamp",
                mock_single,
            ):
                session = MagicMock()
                await get_codes_from_snapshots(
                    session, "https://www.someurl.com", timestamps
                )
                self.assertEqual(mock_single.call_count, len(timestamps))

    async def test_process_url_no_semaphore_deadlock(self):
        """Ensure concurrent process_url callsexceeding semaphore capacity do not deadlock."""
        sem = asyncio.Semaphore(2)
        mock_resp = MagicMock()
        mock_resp.text = AsyncMock(
            return_value='<script src="https://www.googletagmanager.com/gtag/js?id=G-FYS9M99JS7"></script>'
        )
        session = MagicMock()
        session.get.return_value.__aenter__.return_value = mock_resp

        tasks = [
            process_url(
                session=session,
                url=f"https://example{i}.org",
                start_date="20200101000000",
                end_date="20210101000000",
                frequency=None,
                limit=2,
                semaphore=sem,
                skip_current=False,
            )
            for i in range(6)
        ]
        results = await asyncio.wait_for(asyncio.gather(*tasks), timeout=3.0)
        self.assertEqual(len(results), 6)
        self.assertEqual(
            results[0]["https://example0.org"]["current_GA_code"], ["G-FYS9M99JS7"]
        )
