"""
Unit tests for the ForaApiClient class.

This module verifies the network communication layer for the Fora scraper.
It uses `unittest.mock.patch` to intercept HTTP requests, allowing the tests
to simulate various API responses (success, timeouts, malformed data)
without making real network calls.
"""

from unittest.mock import MagicMock, patch

import pytest
import requests

from scrapers.fora.api_client import ForaApiClient


class TestForaApiClient:
    """
    Test suite for the Fora API client.

    These tests validate the client's ability to fetch detailed product
    data, execute the paginated discovery phase to collect product slugs,
    and gracefully handle network failures or incomplete JSON responses.
    """

    # @patch replaces the actual requests.post in api_client with a mock object (mock_post)
    @patch("scrapers.fora.api_client.requests.post")
    def test_fetch_detailed_product_success(self, mock_post):
        """
        Tests a successful request for detailed product information.

        Args:
            mock_post (MagicMock): The mocked requests.post method.
        """
        # 1. Configure the mocked response
        mock_response = MagicMock()
        mock_response.json.return_value = {"item": {"id": 123, "name": "Хліб"}}
        mock_response.raise_for_status = (
            MagicMock()
        )  # Simulate a successful HTTP status code (200 OK)
        mock_post.return_value = mock_response

        # 2. Call the target method
        result = ForaApiClient.fetch_detailed_product("hlib-123")

        # 3. Verify the results
        assert result == {"item": {"id": 123, "name": "Хліб"}}
        # Verify that our client actually called requests.post exactly once
        mock_post.assert_called_once()

    @patch("scrapers.fora.api_client.requests.post")
    def test_fetch_detailed_product_network_error(self, mock_post):
        """
        Tests the client's reaction to network failures or timeouts.

        Args:
            mock_post (MagicMock): The mocked requests.post method.
        """
        # Force the mocked request to raise a network timeout exception
        mock_post.side_effect = requests.exceptions.Timeout("Connection timed out")

        # Verify that the client catches this error and raises its own custom exception
        with pytest.raises(Exception) as exc_info:
            ForaApiClient.fetch_detailed_product("hlib-123")

        assert "Відмова API Фори: Connection timed out" in str(exc_info.value)

    @patch("scrapers.fora.api_client.time.sleep")
    @patch("scrapers.fora.api_client.ForaApiClient.debug_category")
    @patch("scrapers.fora.api_client.requests.post")
    def test_fetch_all_slugs_success(self, mock_post, _mock_debug, _mock_sleep):
        """
        Tests the complex chain of requests (Categories -> Paginated Products).
        """
        mock_items_page1 = MagicMock()
        mock_items_page1.json.return_value = {
            "items": [{"slug": "item1"}, {"slug": "item2"}],
        }

        mock_items_page2 = MagicMock()
        mock_items_page2.json.return_value = {
            "items": [{"slug": "item3"}, {"slug": "item4"}],
        }

        mock_empty = MagicMock()
        mock_empty.json.return_value = {"items": []}

        mock_post.side_effect = [
            mock_items_page1,
            mock_items_page2,
            *([mock_empty] * 16),
        ]

        slugs = ForaApiClient.fetch_all_slugs(max_pages=2)

        assert set(slugs) == {"item1", "item2", "item3", "item4"}
        assert mock_post.call_count == 18

    @patch("scrapers.fora.api_client.ForaApiClient.debug_category")
    @patch("scrapers.fora.api_client.requests.post")
    def test_fetch_all_slugs_category_fail(self, mock_post, _mock_debug):
        """
        Tests resilience when the initial category API endpoint is down.
        """
        mock_post.side_effect = requests.exceptions.ConnectionError("API is down")

        slugs = ForaApiClient.fetch_all_slugs()

        assert slugs == []

    @patch("scrapers.fora.api_client.time.sleep")
    @patch("scrapers.fora.api_client.ForaApiClient.debug_category")
    @patch("scrapers.fora.api_client.requests.post")
    def test_fetch_all_slugs_partial_data(self, mock_post, _mock_debug, _mock_sleep):
        """
        Tests resilience when items lack slugs or the response is malformed.
        """
        mock_items_resp = MagicMock()
        mock_items_resp.json.return_value = {
            "items": [
                {"slug": "valid-item"},
                {"name": "item-without-slug"},
                None,
            ],
        }
        mock_empty = MagicMock()
        mock_empty.json.return_value = {"items": []}

        mock_post.side_effect = [mock_items_resp, *([mock_empty] * 17)]

        slugs = ForaApiClient.fetch_all_slugs(max_pages=1)

        assert slugs == ["valid-item"]
        assert len(slugs) == 1
