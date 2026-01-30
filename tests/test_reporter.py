"""
Unit tests for the Reporter module.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.reporter import ReviewReporter, MarkdownReporter, ReviewResult
from src.analyzer import CodeInfo


class TestReviewResult:
    """Tests for ReviewResult dataclass."""
    
    def test_success_when_review_present(self):
        """Test success property when review is present."""
        result = ReviewResult(
            filepath=Path("/test.py"),
            code_info=None,
            review_text="[BUG] Line 1: Test"
        )
        assert result.success is True
    
    def test_failure_when_error(self):
        """Test success property when error is present."""
        result = ReviewResult(
            filepath=Path("/test.py"),
            code_info=None,
            review_text=None,
            error="File not found"
        )
        assert result.success is False
    
    def test_failure_when_no_review(self):
        """Test success property when no review text."""
        result = ReviewResult(
            filepath=Path("/test.py"),
            code_info=None,
            review_text=None
        )
        assert result.success is False


class TestReviewReporter:
    """Tests for ReviewReporter class."""
    
    @pytest.fixture
    def reporter(self):
        return ReviewReporter()
    
    def test_show_summary_counts_severities(self, reporter):
        """Test that summary correctly counts severities."""
        review_text = """
        [BUG] Line 1: Test bug
        [BUG] Line 2: Another bug
        [WARNING] Line 3: A warning
        [SUGGESTION] Line 4: A suggestion
        """
        counts = reporter.show_summary(review_text)
        
        assert counts.get("BUG") == 2
        assert counts.get("WARNING") == 1
        assert counts.get("SUGGESTION") == 1


class TestMarkdownReporter:
    """Tests for MarkdownReporter class."""
    
    @pytest.fixture
    def md_reporter(self):
        return MarkdownReporter()
    
    def test_generate_report_creates_markdown(self, md_reporter):
        """Test that report generates valid markdown."""
        results = [
            ReviewResult(
                filepath=Path("/test.py"),
                code_info=CodeInfo(
                    filepath=Path("/test.py"),
                    content="print('hello')",
                    line_count=1,
                    is_valid_syntax=True
                ),
                review_text="[BUG] Line 1: Test issue"
            )
        ]
        
        report = md_reporter.generate_report(results, "llama3.2")
        
        assert "# Code Review Report" in report
        assert "llama3.2" in report
        assert "[BUG] Line 1: Test issue" in report
        assert "test.py" in report
    
    def test_generate_report_handles_errors(self, md_reporter):
        """Test that report includes error information."""
        results = [
            ReviewResult(
                filepath=Path("/failed.py"),
                code_info=None,
                review_text=None,
                error="File not found"
            )
        ]
        
        report = md_reporter.generate_report(results, "llama3.2")
        
        assert "File not found" in report
        assert "failed.py" in report
    
    def test_save_report(self, md_reporter, tmp_path):
        """Test saving report to file."""
        content = "# Test Report\n\nTest content"
        output_file = tmp_path / "report.md"
        
        md_reporter.save_report(content, output_file)
        
        assert output_file.exists()
        assert output_file.read_text() == content
