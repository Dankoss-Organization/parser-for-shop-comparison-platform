"""
Unit tests for the SilpoApiClient class.

This module verifies the network communication layer for the Silpo scraper.
It utilizes `unittest.mock.patch` to intercept HTTP GET requests, enabling
the testing of successful data retrieval, error handling, and complex
pagination logic without making actual network calls.
"""

from unittest.mock import MagicMock, patch

import pytest
import requests

from scrapers.silpo.api_client import SilpoApiClient


class TestSilpoApiClient:
    """
    Test suite for the Silpo API client.

    These tests validate the client's ability to fetch detailed product
    information, handle HTTP exceptions, navigate through paginated
    product lists (Discovery phase), and terminate loops efficiently
    when no more data is available.
    """

    @patch("scrapers.silpo.api_client.requests.get")
    def test_fetch_detailed_product_success(self, mock_get):
        """
        Tests the successful retrieval of detailed product information.

        Verifies that the client correctly executes a GET request and
        returns the parsed JSON response when the API call is successful.

        Args:
            mock_get (MagicMock): The mocked requests.get method.
        """
        # Configure the fake response from Silpo
        mock_response = MagicMock()
        mock_response.json.return_value = {"title": "Банан", "externalProductId": "123"}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        result = SilpoApiClient.fetch_detailed_product("banan-123")

        assert result["title"] == "Банан"
        # Verify that exactly one GET request was executed
        mock_get.assert_called_once()

    @patch("scrapers.silpo.api_client.requests.get")
    def test_fetch_detailed_product_error(self, mock_get):
        """
        Tests error handling during detailed product retrieval.

        Verifies that HTTP errors (such as 404 Not Found or timeouts)
        are caught and wrapped in a custom application exception.

        Args:
            mock_get (MagicMock): The mocked requests.get method.
        """
        mock_get.side_effect = requests.exceptions.HTTPError("404 Not Found")

        with pytest.raises(Exception) as exc_info:
            SilpoApiClient.fetch_detailed_product("unknown-slug")

        assert "Відмова API Сільпо" in str(exc_info.value)

    @patch("scrapers.silpo.api_client.time.sleep")
    @patch("scrapers.silpo.api_client.requests.get")
    def test_fetch_all_slugs_pagination(self, mock_get, _mock_sleep):
        """
        Tests the product discovery phase across multiple pages.
        """
        mock_resp_p1 = MagicMock()
        mock_resp_p1.json.return_value = {
            "items": [{"slug": "apple"}, {"slug": "pear"}]
        }

        mock_resp_p2 = MagicMock()
        mock_resp_p2.json.return_value = {"items": [{"slug": "orange"}]}

        mock_resp_empty = MagicMock()
        mock_resp_empty.json.return_value = {"items": []}

        mock_get.side_effect = [mock_resp_p1, mock_resp_p2, *([mock_resp_empty] * 17)]

        slugs = SilpoApiClient.fetch_all_slugs(max_pages=2)

        assert len(slugs) == 3
        assert "apple" in slugs
        assert "orange" in slugs
        assert mock_get.call_count == 19

    @patch("scrapers.silpo.api_client.time.sleep")
    @patch("scrapers.silpo.api_client.requests.get")
    def test_fetch_all_slugs_empty_stop(self, mock_get, _mock_sleep):
        """
        Tests the early termination of the pagination loop per category.
        """
        mock_resp_empty = MagicMock()
        mock_resp_empty.json.return_value = {"items": []}
        mock_get.return_value = mock_resp_empty

        slugs = SilpoApiClient.fetch_all_slugs(max_pages=5)

        assert slugs == []
        assert mock_get.call_count == 18
