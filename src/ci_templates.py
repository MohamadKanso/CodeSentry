"""
CI Templates Module - Generators for CI/CD configuration files.
"""

from pathlib import Path


class CIGenerator:
    """Generates CI/CD configuration files."""
    
    GITHUB_ACTION_TEMPLATE = """name: CodeSentry AI Review

on:
  pull_request:
    paths:
      - '**/*.py'
  push:
    branches:
      - main
      - master
    paths:
      - '**/*.py'

jobs:
  review:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write
    
    steps:
      - name: Checkout code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.10'

      - name: Install Ollama
        run: curl -fsSL https://ollama.com/install.sh | sh

      - name: Start Ollama
        run: |
          ollama serve &
          sleep 5
          ollama pull {model}

      - name: Install CodeSentry
        run: pip install -r requirements.txt

      - name: Run Code Review
        run: |
          # Review changed files
          if [ "${{ github.event_name }}" == "pull_request" ]; then
            # Compare with base branch
            python -m src.main review-git --commit "origin/${{ github.base_ref }}" --min-severity warning
          else
            # On manual push or main branch, review last commit
            python -m src.main review-git --commit HEAD~1 --min-severity warning
          fi
"""

    def generate_github_action(self, output_path: Path, model: str = "llama3.2") -> Path:
        """
        Generate a GitHub Actions workflow file.
        
        Args:
            output_path: Path to write the workflow file (e.g., .github/workflows/codesentry.yml).
            model: Ollama model to use in CI.
            
        Returns:
            Path to the generated file.
        """
        content = self.GITHUB_ACTION_TEMPLATE.format(model=model)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
        
        return output_path
