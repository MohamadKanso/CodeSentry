"""
Unit tests for AutoFix module.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.autofix import AutoFixer


class TestAutoFix:
    
    @pytest.fixture
    def fixer(self):
        reviewer = MagicMock()
        return AutoFixer(reviewer)
    
    def test_extract_code_block_python(self, fixer):
        text = """Here is the fix:
```python
def fixed():
    pass
```
Hope it helps."""
        code = fixer._extract_code_block(text)
        assert code == "def fixed():\n    pass"
        
    def test_extract_code_block_generic(self, fixer):
        text = """
```
def fixed():
    pass
```
"""
        code = fixer._extract_code_block(text)
        assert code == "def fixed():\n    pass"

    def test_extract_code_block_none(self, fixer):
        text = "No code block here."
        code = fixer._extract_code_block(text)
        assert code is None
