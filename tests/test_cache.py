"""
Unit tests for Cache module.
"""

import pytest
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cache import ReviewCache
from src.config import ReviewConfig


class TestReviewCache:
    
    @pytest.fixture
    def cache(self, tmp_path):
        return ReviewCache(cache_dir=tmp_path)
    
    @pytest.fixture
    def config(self):
        return ReviewConfig()
    
    def test_cache_miss(self, cache, config):
        result = cache.get_cached_result("test.py", "content", config, "llama3.2")
        assert result is None
        
    def test_cache_hit(self, cache, config):
        cache.cache_result("test.py", "content", config, "llama3.2", "review result")
        
        result = cache.get_cached_result("test.py", "content", config, "llama3.2")
        assert result == "review result"
        
    def test_cache_miss_on_content_change(self, cache, config):
        cache.cache_result("test.py", "content1", config, "llama3.2", "review1")
        
        result = cache.get_cached_result("test.py", "content2", config, "llama3.2")
        assert result is None
        
    def test_cache_miss_on_config_change(self, cache):
        config1 = ReviewConfig(min_severity="warning")
        config2 = ReviewConfig(min_severity="bug")
        
        cache.cache_result("test.py", "content", config1, "llama3.2", "review1")
        
        result = cache.get_cached_result("test.py", "content", config2, "llama3.2")
        assert result is None
        
    def test_clear_cache(self, cache, config):
        cache.cache_result("test.py", "content", config, "llama3.2", "review")
        assert cache.get_stats()["entries"] == 1
        
        cache.clear()
        assert cache.get_stats()["entries"] == 0
