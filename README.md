# CodeSentry - Local AI Code Review Assistant

A powerful Python CLI tool that uses a locally-running LLM (Ollama) to review Python code, detect bugs, suggest improvements, and explain complex code sections.

## Features

- 🔍 **Single File Analysis** - Review any Python file
- 📁 **Batch Processing** - Recursively scan directories with parallel processing
- 🚀 **Smart Caching** - Instantly retrieves results for unchanged files
- 📝 **Report Generation** - Export detailed reviews to Markdown
- 🌳 **Git Integration** - Review staged files or specific commits
- 💬 **Interactive Mode** - Ask follow-up questions about the code
- 🛠️ **Auto-Fix** - Automatically generate and apply code fixes
- ⚙️ **Configurable** - YAML config, severity filtering, custom prompts
- 🔄 **CI/CD Ready** - Generate GitHub Actions workflows

## Requirements

- macOS / Linux / Windows (WSL)
- Python 3.10+
- [Ollama](https://ollama.ai/) with Llama 3.2, Qwen 2.5, or Phi-3

## Installation

1. **Install Ollama**:
   ```bash
   brew install ollama
   ```

2. **Pull a model**:
   ```bash
   ollama pull llama3.2  # Recommended for speed
   # or
   ollama pull qwen2.5:7b-instruct  # Recommended for accuracy
   ```

3. **Start Ollama**:
   ```bash
   ollama serve
   ```

4. **Install CodeSentry**:
   ```bash
   cd CodeSentry_Local
   pip install -r requirements.txt
   ```

## Usage Guides

### 1. Basic Code Review
Review a single file or an entire directory.

```bash
# Review a file
python -m src.main review src/main.py

# Review a directory (recursive)
python -m src.main review ./src --recursive

# Save report to Markdown
python -m src.main review ./src -r --output review_report.md
```

### 2. Git Integration
Review changes in your git repository.

```bash
# Review staged changes (Pre-commit)
python -m src.main review-git --staged

# Review changes in a specific commit
python -m src.main review-git --commit HEAD~1

# Install pre-commit hook automatically
python -m src.main install-hook
```

### 3. Interactive Mode & Auto-Fix
Interact with the LLM to understand or fix code.

```bash
# Interactive mode (Ask questions)
python -m src.main review my_script.py --interactive

# Auto-fix issues (Generates and applies fixes)
python -m src.main fix my_script.py
```

### 4. Configuration
Customize behavior via `config.yaml` or CLI flags.

```bash
# Generate default config
python -m src.main init-config

# Use config file
python -m src.main review . --config config.yaml

# Filter by severity
python -m src.main review . --min-severity warning
```

**Configuration Options (`config.yaml`):**
```yaml
model: llama3.2
parallel_jobs: 4
cache_enabled: true
min_severity: suggestion
focus: [bugs, security, performance]
```

### 5. Caching & Performance
CodeSentry caches reviews to avoid re-analyzing unchanged files.

```bash
# Check cache stats
python -m src.main cache --stats

# Clear cache
python -m src.main cache --clear

# Force re-analysis
python -m src.main review . --no-cache
```

### 6. CI/CD Integration
Generate a GitHub Actions workflow to run reviews on Pull Requests.

```bash
python -m src.main ci-config --output .github/workflows/codesentry.yml
```

## Project Structure

```
CodeSentry_Local/
├── src/
│   ├── main.py            # CLI entry point
│   ├── analyzer.py        # AST parsing & file scanning
│   ├── llm_interface.py   # Ollama communication
│   ├── reporter.py        # Rich terminal output & Markdown
│   ├── config.py          # Configuration management
│   ├── cache.py           # SQLite caching
│   ├── git_integration.py # Git operations
│   ├── interactive.py     # Interactive session logic
│   ├── autofix.py         # Fix generation logic
│   └── ci_templates.py    # CI workflow generators
├── prompts/
│   └── review_prompt.txt
├── tests/                 # Comprehensive test suite
├── config.yaml            # Configuration file
└── requirements.txt
```

## License

MIT
