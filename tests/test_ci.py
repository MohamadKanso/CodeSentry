"""
Unit tests for CI Templates logic.
"""

import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.ci_templates import CIGenerator


class TestCIGenerator:
    
    def test_generate_github_action(self, tmp_path):
        generator = CIGenerator()
        output = tmp_path / "workflow.yml"
        
        generator.generate_github_action(output, model="test-model")
        
        assert output.exists()
        content = output.read_text()
        assert "ollama pull test-model" in content
        assert "CodeSentry AI Review" in content
