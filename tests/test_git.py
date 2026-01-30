"""
Unit tests for Git Integration module.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.git_integration import GitIntegration, GitFile


class TestGitIntegration:
    
    @pytest.fixture
    def git(self, tmp_path):
        return GitIntegration(repo_path=tmp_path)
    
    @patch("subprocess.run")
    def test_is_git_repo_true(self, mock_run, git):
        mock_run.return_value = MagicMock(returncode=0)
        assert git.is_git_repo() is True
        
    @patch("subprocess.run")
    def test_is_git_repo_false(self, mock_run, git):
        mock_run.return_value = MagicMock(returncode=128)
        assert git.is_git_repo() is False

    @patch("subprocess.run")
    def test_get_changed_files(self, mock_run, git):
        # Mock git diff output
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="M\tsrc/main.py\nA\tsrc/new.py\nD\tsrc/deleted.py"
        )
        
        files = git.get_changed_files()
        
        # Should contain modified and added files, exclude deleted
        assert len(files) == 2
        assert files[0].path == Path("src/main.py")
        assert files[0].status == "M"
        assert files[1].path == Path("src/new.py")
        assert files[1].status == "A"
