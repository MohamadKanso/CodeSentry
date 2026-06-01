# CodeSentry

An AI code review and auto fix tool. It automatically detects and corrects Python syntax errors, logic bugs and security risks using local LLMs via Ollama.

[Visit the live demo](https://mohamadkanso.github.io/CodeSentry/)

![CodeSentry demo visual](src/web_ui/public/assets/codesentry-hero.png)

## What CodeSentry Does

CodeSentry is a local AI review assistant for Python projects. You point it at a file, folder, Git change, or CI workflow, and it helps find problems before they become painful.

It focuses on four practical review questions:

- Is the Python code valid and readable?
- Are there bugs or risky logic paths?
- Are there security issues worth fixing now?
- Can CodeSentry suggest a clean fix without sending private code to a hosted AI tool?

## Why I Built It

AI engineering moves quickly. A small bug, a weak token check, or a rushed pull request can slow the whole project down. CodeSentry was created to give developers a private second reviewer that runs close to the code.

![Why CodeSentry exists](src/web_ui/public/assets/codesentry-why.png)

## How It Works

1. CodeSentry reads your Python code.
2. It checks syntax with Python's built-in parser.
3. It prepares line-numbered context for review.
4. A local Ollama model reviews the code.
5. Results are cached so unchanged files review faster.
6. The auto-fix flow can create a patch preview.
7. Git and GitHub Actions support make it useful before commits and pull requests.

![CodeSentry build process](src/web_ui/public/assets/codesentry-process.png)

## Try It Locally

Install Ollama and pull a model:

```bash
ollama pull llama3.2
ollama serve
```

Install CodeSentry:

```bash
pip install -r requirements.txt
```

Review a file:

```bash
python -m src.main review src/main.py
```

Review a folder:

```bash
python -m src.main review ./src --recursive
```

Generate a Markdown report:

```bash
python -m src.main review ./src --recursive --output review_report.md
```

Review staged Git changes:

```bash
python -m src.main review-git --staged
```

Generate a GitHub Actions workflow:

```bash
python -m src.main ci-config --output .github/workflows/codesentry.yml
```

## Live Demo

The public demo is a static interactive walkthrough, so anyone can visit it without installing Python, Ollama, or Node.

It includes:

- a clickable demo of the review and auto-fix loop
- the reason CodeSentry was created
- process documentation for the build
- a simple README-style explanation for non-technical visitors

Demo: <https://mohamadkanso.github.io/CodeSentry/>

## Project Structure

```text
CodeSentry/
├── src/
│   ├── main.py
│   ├── analyzer.py
│   ├── llm_interface.py
│   ├── autofix.py
│   ├── cache.py
│   ├── server.py
│   └── web_ui/
├── tests/
├── prompts/
├── docs/
└── README.md
```

## License

MIT
