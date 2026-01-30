"""
Unit tests for the Config module.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import ReviewConfig, load_config, save_config, get_default_config


class TestReviewConfig:
    """Tests for ReviewConfig dataclass."""
    
    def test_default_values(self):
        """Test default config values."""
        config = ReviewConfig()
        
        assert config.model == "llama3.2"
        assert "bugs" in config.focus
        assert config.min_severity == "suggestion"
        assert config.recursive is True
    
    def test_should_include_severity_bug(self):
        """Test severity filtering for bugs."""
        config = ReviewConfig(min_severity="bug")
        
        assert config.should_include_severity("bug") is True
        assert config.should_include_severity("security") is False
        assert config.should_include_severity("suggestion") is False
    
    def test_should_include_severity_warning(self):
        """Test severity filtering for warnings."""
        config = ReviewConfig(min_severity="warning")
        
        assert config.should_include_severity("bug") is True
        assert config.should_include_severity("security") is True
        assert config.should_include_severity("warning") is True
        assert config.should_include_severity("suggestion") is False
    
    def test_to_dict(self):
        """Test converting config to dictionary."""
        config = ReviewConfig(model="phi3")
        data = config.to_dict()
        
        assert data["model"] == "phi3"
        assert isinstance(data["focus"], list)
    
    def test_from_dict(self):
        """Test creating config from dictionary."""
        data = {"model": "phi3", "min_severity": "warning"}
        config = ReviewConfig.from_dict(data)
        
        assert config.model == "phi3"
        assert config.min_severity == "warning"


class TestConfigIO:
    """Tests for config file I/O."""
    
    def test_save_and_load_config(self, tmp_path):
        """Test saving and loading config."""
        config = ReviewConfig(model="test-model", min_severity="warning")
        config_file = tmp_path / "config.yaml"
        
        save_config(config, config_file)
        loaded = load_config(config_file)
        
        assert loaded.model == "test-model"
        assert loaded.min_severity == "warning"
    
    def test_load_missing_file(self, tmp_path):
        """Test loading non-existent config file."""
        with pytest.raises(FileNotFoundError):
            load_config(tmp_path / "nonexistent.yaml")
    
    def test_get_default_config(self):
        """Test getting default config."""
        config = get_default_config()
        
        assert isinstance(config, ReviewConfig)
        assert config.model == "llama3.2"
