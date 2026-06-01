"""
Code Analyzer Module - Handles code parsing and preparation.
"""

import ast
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Generator


@dataclass
class CodeInfo:
    """Container for analyzed code information."""
    filepath: Path
    content: str
    line_count: int
    is_valid_syntax: bool
    syntax_error: Optional[str] = None
    numbered_content: Optional[str] = None


class CodeAnalyzer:
    """Analyzes and prepares Python code for review."""
    
    DEFAULT_EXCLUDES = {
        "__pycache__", ".git", ".venv", "venv", 
        "node_modules", ".pytest_cache", ".tox", "build", "dist"
    }
    
    def __init__(self, exclude_patterns: Optional[list[str]] = None):
        """
        Initialize the code analyzer.
        
        Args:
            exclude_patterns: Directory patterns to exclude from scanning.
        """
        self.exclude_patterns = set(exclude_patterns or []) | self.DEFAULT_EXCLUDES
    
    def read_file(self, filepath: str | Path) -> CodeInfo:
        """
        Read and analyze a Python file.
        
        Args:
            filepath: Path to the Python file.
            
        Returns:
            CodeInfo object with file contents and metadata.
            
        Raises:
            FileNotFoundError: If the file doesn't exist.
            ValueError: If the file is not a Python file.
        """
        path = Path(filepath)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {filepath}")
        
        if path.suffix != ".py":
            raise ValueError(f"Not a Python file: {filepath}")
        
        content = path.read_text(encoding="utf-8")
        line_count = len(content.splitlines())
        
        # Check syntax validity
        is_valid, syntax_error = self._check_syntax(content)
        
        # Create numbered version for context
        numbered = self._add_line_numbers(content)
        
        return CodeInfo(
            filepath=path,
            content=content,
            line_count=line_count,
            is_valid_syntax=is_valid,
            syntax_error=syntax_error,
            numbered_content=numbered
        )
    
    def scan_directory(
        self, 
        directory: str | Path, 
        recursive: bool = True
    ) -> Generator[Path, None, None]:
        """
        Scan a directory for Python files.
        
        Args:
            directory: Path to the directory to scan.
            recursive: If True, scan subdirectories recursively.
            
        Yields:
            Paths to Python files found.
            
        Raises:
            FileNotFoundError: If directory doesn't exist.
            ValueError: If path is not a directory.
        """
        path = Path(directory)
        
        if not path.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")
        
        if not path.is_dir():
            raise ValueError(f"Not a directory: {directory}")
        
        pattern = "**/*.py" if recursive else "*.py"
        
        for py_file in path.glob(pattern):
            # Skip excluded directories
            if any(excl in py_file.parts for excl in self.exclude_patterns):
                continue
            yield py_file
    
    def analyze_batch(
        self, 
        files: list[Path]
    ) -> list[tuple[Path, Optional[CodeInfo], Optional[str]]]:
        """
        Analyze multiple files.
        
        Args:
            files: List of file paths to analyze.
            
        Returns:
            List of tuples: (filepath, CodeInfo or None, error message or None)
        """
        results = []
        for filepath in files:
            try:
                code_info = self.read_file(filepath)
                results.append((filepath, code_info, None))
            except Exception as e:
                results.append((filepath, None, str(e)))
        return results
    
    def _check_syntax(self, code: str) -> tuple[bool, Optional[str]]:
        """
        Check if the code has valid Python syntax.
        
        Args:
            code: Python source code.
            
        Returns:
            Tuple of (is_valid, error_message).
        """
        try:
            ast.parse(code)
            return True, None
        except SyntaxError as e:
            # Format: Line 10, Col 5: invalid syntax
            error_msg = f"Line {e.lineno}, Col {e.offset}: {e.msg}"
            return False, error_msg
    
    def _add_line_numbers(self, code: str) -> str:
        """
        Add line numbers to code for reference.
        
        Args:
            code: Python source code.
            
        Returns:
            Code with line numbers prefixed.
        """
        lines = code.splitlines()
        width = len(str(len(lines)))
        numbered_lines = [
            f"{i+1:>{width}} | {line}" 
            for i, line in enumerate(lines)
        ]
        return "\n".join(numbered_lines)

    def prepare_for_review(self, code_info: CodeInfo) -> str:
        """
        Return syntax context and line-numbered code for the LLM reviewer.
        """
        sections = []

        if not code_info.is_valid_syntax:
            sections.append(
                "Syntax check: failed\n"
                f"Parser message: {code_info.syntax_error}\n"
            )
        else:
            sections.append("Syntax check: passed\n")

        sections.append("Code with line numbers:\n")
        sections.append(code_info.numbered_content or code_info.content)
        return "\n".join(sections)

    def heuristic_fix_syntax(self, code: str) -> tuple[str, list[str]]:
        """
        Attempt to fix common syntax errors using heuristics (Stage 0).
        
        Args:
            code: The source code.
            
        Returns:
            Tuple of (fixed_code, list_of_fixes_applied)
        """
        import re
        lines = code.splitlines()
        fixed_lines = []
        fixes = []
        
        for i, line in enumerate(lines):
            original = line
            stripped = line.strip()
            
            # 1. Missing Colon
            # Pattern: starts with def/class/if/else/elif/for/while/try/except/finally
            # Ends without colon, creates a block
            if re.match(r'^\s*(def|class|if|else|elif|for|while|try|except|finally)\b', line):
                 if not stripped.endswith(':') and not stripped.endswith('\\'):
                     # Check if it's a multiline statement (basic check)
                     if not stripped.endswith('(') and not stripped.endswith(','):
                         line = line + ":"
                         fixes.append(f"Line {i+1}: Added missing colon")

            # 2. Assignment in conditional (if x = 0:)
            # pattern: start with if/elif/while, then content, then =, then content, then :
            if re.match(r'^\s*(if|elif|while)\s+[^=]+=[^=]+:', line):
                 # Replace single = with ==, but ignore >=, <=, ==, !=
                 if "=" in line and "==" not in line and "!=" not in line and ">=" not in line and "<=" not in line:
                     # Replace the first occurrences of "=" with "=="
                     # We use a regex to replace "=" that is NOT surrounded by other chars making it valid
                     # Actually, the simple check above helps. Let's just replace first "="
                     line = line.replace("=", "==", 1)
                     fixes.append(f"Line {i+1}: Fixed assignment in conditional")

            # 3. Typo: retrn -> return
            if "retrn " in line:
                line = line.replace("retrn ", "return ")
                fixes.append(f"Line {i+1}: Fixed typo 'retrn'")

            # 4. Fix missing indentation (Stateful check)
            # If previous non-empty line ended with ':', this line MUST be indented relative to it.
            # (Simple heuristic: if curr indent <= prev indent, add 4 spaces)
            if i > 0:
                prev_line = lines[i-1]
                # Find last non-empty line
                lookback = 1
                while i - lookback >= 0 and not lines[i-lookback].strip():
                    lookback += 1
                
                if i - lookback >= 0:
                    last_code_line = lines[i-lookback]
                    if last_code_line.strip().endswith(":"):
                        # Get indent of previous line
                        prev_indent = len(last_code_line) - len(last_code_line.lstrip())
                        curr_indent = len(line) - len(line.lstrip())
                        
                        # Only fix if it has content and is not properly indented
                        if line.strip() and curr_indent <= prev_indent:
                            # Add indentation (4 spaces)
                            line = " " * (prev_indent + 4) + line.lstrip()
                            fixes.append(f"Line {i+1}: Fixed indentation")

            # 5. Fix unexpected indentation
            # If line is indented MORE than prev, and prev didn't start a block (no :), 
            # and it's not a continuation (line continuation char or open parenthesis).
            if i > 0:
                prev_line = lines[i-1]
                # Skip empty lines for lookback
                lookback = 1
                while i - lookback >= 0 and not lines[i-lookback].strip():
                    lookback += 1
                
                if i - lookback >= 0:
                    last_code_line = lines[i-lookback]
                    stripped_last = last_code_line.strip()
                    
                    if not stripped_last.endswith(":") and not stripped_last.endswith("\\") and \
                       not stripped_last.endswith("(") and not stripped_last.endswith("[") and \
                       not stripped_last.endswith("{") and not stripped_last.endswith(","):
                        
                        prev_indent = len(last_code_line) - len(last_code_line.lstrip())
                        curr_indent = len(line) - len(line.lstrip())
                        
                        if curr_indent > prev_indent:
                            # Unexpected indent. Fix it to match prev indent.
                            line = " " * prev_indent + line.lstrip()
                            fixes.append(f"Line {i+1}: Fixed unexpected indentation")

            # 6. Mismatched parentheses (naive check per line)
            # If line has imbalance of ( and ), try to fix.
            # Only fix if it's obvious, e.g. missing closing paren at end of line
            open_parens = line.count('(')
            close_parens = line.count(')')
            if open_parens > close_parens:
                # Naive fix: Add closing paren at end
                # Check if it ends with colon
                if line.strip().endswith(':'):
                    # insert before colon
                    line = line.rstrip()[:-1] + ")" + ":"
                else:
                    line = line.rstrip() + ")"
                fixes.append(f"Line {i+1}: Fixed missing closing parenthesis")
            
            fixed_lines.append(line)
            
        return "\n".join(fixed_lines), fixes
