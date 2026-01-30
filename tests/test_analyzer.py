"""
Unit tests for the CodeAnalyzer module.
"""

import pytest
from pathlib import Path
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.analyzer import CodeAnalyzer, CodeInfo


class TestCodeAnalyzer:
    """Tests for CodeAnalyzer class."""
    
    @pytest.fixture
    def analyzer(self):
        """Create a fresh analyzer instance."""
        return CodeAnalyzer()
    
    @pytest.fixture
    def sample_file(self):
        """Path to sample buggy file."""
        return Path(__file__).parent / "test_files" / "sample_buggy.py"
    
    def test_read_file_success(self, analyzer, sample_file):
        """Test reading a valid Python file."""
        result = analyzer.read_file(sample_file)
        
        assert isinstance(result, CodeInfo)
        assert result.filepath == sample_file
        assert result.line_count > 0
        assert len(result.content) > 0
    
    def test_read_file_not_found(self, analyzer):
        """Test reading a non-existent file."""
        with pytest.raises(FileNotFoundError):
            analyzer.read_file("/nonexistent/file.py")
    
    def test_read_file_not_python(self, analyzer, tmp_path):
        """Test reading a non-Python file."""
        text_file = tmp_path / "test.txt"
        text_file.write_text("Hello world")
        
        with pytest.raises(ValueError):
            analyzer.read_file(text_file)
    
    def test_syntax_check_valid(self, analyzer, sample_file):
        """Test syntax checking on valid code."""
        result = analyzer.read_file(sample_file)
        assert result.is_valid_syntax is True
        assert result.syntax_error is None
    
    def test_syntax_check_invalid(self, analyzer, tmp_path):
        """Test syntax checking on invalid code."""
        bad_code = tmp_path / "bad.py"
        bad_code.write_text("def broken(\n    pass")
        
        result = analyzer.read_file(bad_code)
        assert result.is_valid_syntax is False
        assert result.syntax_error is not None
    
    def test_line_numbers_added(self, analyzer, sample_file):
        """Test that line numbers are added correctly."""
        result = analyzer.read_file(sample_file)
        
        assert result.numbered_content is not None
        # First line should start with "1 |"
        first_line = result.numbered_content.split("\n")[0]
        assert "1" in first_line
        assert "|" in first_line
    
    def test_prepare_for_review(self, analyzer, sample_file):
        """Test preparing code for review."""
        code_info = analyzer.read_file(sample_file)
        prepared = analyzer.prepare_for_review(code_info)
        
        assert len(prepared) > 0
        # Should contain line numbers
        assert "|" in prepared


class TestCodeInfo:
    """Tests for CodeInfo dataclass."""
    
    def test_code_info_creation(self):
        """Test creating a CodeInfo instance."""
        info = CodeInfo(
            filepath=Path("/test.py"),
            content="print('hello')",
            line_count=1,
            is_valid_syntax=True
        )
        
        assert info.filepath == Path("/test.py")
        assert info.line_count == 1
        assert info.is_valid_syntax is True
        assert info.syntax_error is None
