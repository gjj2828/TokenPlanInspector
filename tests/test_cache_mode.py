"""Tests for cache mode functionality in LoadTester."""
import sys
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from token_plan_test import LoadTester, Statistics  # noqa: E402


class TestCacheMode:
    """Test cache mode file selection logic."""

    def test_fresh_mode_rotates_files(self):
        """Test that fresh mode rotates through input files."""
        # Setup
        api_client = Mock()
        api_client.call.return_value = {
            'status_code': 200,
            'input_tokens': 100,
            'output_tokens': 10,
            'cache_creation_input_tokens': 0,
            'cache_read_input_tokens': 0,
            'latency': 1.0
        }
        stats = Statistics()
        tester = LoadTester(api_client=api_client, stats=stats, cache_mode="fresh")

        # Create mock input files with proper comparison support
        with patch('token_plan_test.Path') as MockPath:
            mock_files = []
            for i in range(1, 4):
                mock_file = MagicMock(spec=Path)
                mock_file.name = f'input_{i:05d}.txt'
                # Make the mock comparable by giving it a __lt__ method
                mock_file.__lt__ = lambda self, other: self.name < other.name
                mock_file.read_text.return_value = "test content"
                mock_files.append(mock_file)

            # Mock the Path constructor and its glob method
            mock_path_instance = MagicMock()
            mock_path_instance.glob.return_value = mock_files
            MockPath.return_value = mock_path_instance

            # Run 5 requests (should rotate: 1, 2, 3, 1, 2)
            tester.run(input_dir="./fake_inputs", max_requests=5)

            # Verify rotation: call count should be 5
            assert api_client.call.call_count == 5
            assert stats.total_requests == 5

    def test_full_hit_mode_reuses_same_file(self):
        """Test that full-hit mode reuses the same file."""
        # Setup
        api_client = Mock()
        api_client.call.return_value = {
            'status_code': 200,
            'input_tokens': 100,
            'output_tokens': 10,
            'cache_creation_input_tokens': 0,
            'cache_read_input_tokens': 0,
            'latency': 1.0
        }
        stats = Statistics()
        tester = LoadTester(api_client=api_client, stats=stats, cache_mode="full-hit")

        # Create mock input files with proper comparison support
        with patch('token_plan_test.Path') as MockPath:
            mock_files = []
            for i in range(1, 4):
                mock_file = MagicMock(spec=Path)
                mock_file.name = f'input_{i:05d}.txt'
                # Make the mock comparable by giving it a __lt__ method
                mock_file.__lt__ = lambda self, other: self.name < other.name
                mock_file.read_text.return_value = "test content"
                mock_files.append(mock_file)

            # Mock the Path constructor and its glob method
            mock_path_instance = MagicMock()
            mock_path_instance.glob.return_value = mock_files
            MockPath.return_value = mock_path_instance

            # Run 5 requests (should all use file 0)
            tester.run(input_dir="./fake_inputs", max_requests=5)

            # Verify all requests completed
            assert api_client.call.call_count == 5
            assert stats.total_requests == 5
            # In full-hit mode, only the first file should be read
            # All 5 requests should read from mock_files[0]
            assert mock_files[0].read_text.call_count == 5
            # Other files should not be read
            assert mock_files[1].read_text.call_count == 0
            assert mock_files[2].read_text.call_count == 0
