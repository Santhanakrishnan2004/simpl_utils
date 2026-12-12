# simplutils

### One Python toolkit. Your everyday developer utilities.

**Stop rewriting the same utility functions. Stop installing multiple packages for simple tasks. Just use `simplutils`.**

` simplutils` is an all-in-one Python developer toolkit that brings everyday utilities into a single package. Use it through a command-line interface, an interactive menu, a Python API, or a local web UI.

From encoding and hashing to PDF processing, image manipulation, data conversion, PII redaction, and AI-powered text processing — everything is accessible through one consistent interface.

<p align="center">
  <strong>53 utilities · 16 groups · 4 ways to use · Local-first</strong>
</p>

---

## Why simplutils?

Developers repeatedly write the same small snippets, install separate libraries, or search for quick online tools to perform everyday tasks.

I built `simplutils` to make those workflows simpler.

- **One installation:** Access a collection of everyday developer utilities from one package.
- **Four interfaces:** Use the same tools through Python, CLI, interactive menu, or web UI.
- **No memorization:** The interactive menu guides you through tools and their options.
- **Local-first:** Most utilities process data directly on your machine.
- **Optional dependencies:** Install only the extras you need.
- **AI when you need it:** Use local Ollama or configure an OpenAI-compatible provider.
- **Developer-friendly:** Consistent commands, helpful errors, typo suggestions, and structured logging.

## Quick look

### 1. Install

```bash
python -m pip install simplutils
```

### 2. Run the interactive menu

```bash
simplutils
```

### 3. Or use commands directly

```bash
simplutils b64-encode "hello world"
simplutils hash "hello" --algo sha256
simplutils json-format -f config.json
simplutils pii-redact -f server.log
```

### 4. Or use it in Python

```python
import simplutils as su

encoded = su.b64_encode("hello world")
digest = su.hash_text("hello", algo="sha256")

print(encoded)
print(digest)
```

### 5. Prefer a visual interface?

```bash
python -m pip install "simplutils[ui]"
simplutils ui
```

Opens a local web interface at `http://localhost:8080`.

---

## Features

| Category | Capabilities |
|---|---|
| Encoding | Base64, URL, Hex, HTML |
| Hashing & Security | Hashing, HMAC, JWT decoding |
| JSON & Data | Formatting, minification, JSON/YAML/CSV conversion, nested data search |
| File Processing | PDF and image conversion, Base64 file handling |
| Image Processing | Resize, compress, convert, inspect |
| PDF Tools | Merge, split, extract pages, inspect, extract text |
| Privacy | PII scanning, redaction, sensitive data detection |
| Text Processing | Regex, case conversion, slugify, diff, word count |
| Generators | UUID, secure passwords, random text |
| Time | Timestamp conversion, date conversion, current time |
| QR Codes | Generate QR codes and display them in the terminal |
| AI / LLM | Summarization, structured JSON extraction, classification |

**53 utilities across 16 groups.**

See the complete command reference and examples in the [documentation](https://simplutils.santhanakrishnan.dev).

---

## Four ways to use simplutils

### 1. Command-line interface

Designed for quick operations, scripting, and automation.

```bash
# Encoding
simplutils b64-encode "hello world"
simplutils url-encode "hello world"

# Hashing
simplutils hash "hello" --algo sha256

# JSON
simplutils json-format -f config.json
simplutils json-minify -f config.json

# Image processing
simplutils image-resize photo.png --width 800 -o small.png

# PDF processing
simplutils pdf-merge cover.pdf report.pdf -o combined.pdf

# Privacy
simplutils pii-scan -f server.log
simplutils pii-redact -f server.log -o clean.log

# Generators
simplutils uuid --count 3
simplutils password --length 20
```

Supports:
- File input and output.
- Standard input and output piping.
- Command-specific options.
- Helpful error messages and typo suggestions.
- Exit codes for scripts and CI workflows.

### 2. Interactive menu

Don't remember commands or flags? Just run:

```bash
simplutils
```

The interactive menu provides a guided experience.

- Browse all available utilities.
- Search tools by name or keyword.
- Select tools using numbers or text.
- Enter input step by step.
- View available options and their defaults.
- Drag and drop file paths into the terminal.
- Save generated results to files.

No need to memorize commands.

### 3. Python library

Use the utilities directly in your applications and scripts.

```python
import simplutils as su

# Encoding
su.b64_encode("hello world")

# Hashing
su.hash_text("hello", algo="sha256")

# JSON
su.json_format('{"name":"Sandy","role":"developer"}')

# Text processing
su.slugify("Hello, World!")
su.case_convert("hello world", style="snake")

# PII redaction
su.pii_redact("Contact me at hello@example.com")

# Data searching
data = {
    "users": [
        {"name": "Alice", "city": "Chennai"},
        {"name": "Bob", "city": "Pune"}
    ]
}

su.map_search(data, query="city")
```

The package also exposes a central tool registry:

```python
import simplutils as su

for name, tool in su.TOOLS.items():
    print(name, "-", tool.description)
```

### 4. Local web UI

Prefer clicking over typing commands?

```bash
pip install "simplutils[ui]"
simplutils ui
```

Features include:

- Searchable utility sidebar.
- Grouped tools and active tool selection.
- Text input and file uploads.
- Configurable options.
- Copy and download controls.
- Image previews.
- Responsive layout.
- Dark mode.

The UI runs locally on your machine and does not require hosting a web application.

---

## Installation

**Requirements:** Python 3.9 or newer.

### Basic installation

```bash
python -m pip install simplutils
```

The core installation requires no additional third-party dependencies.

### Install optional features

| Installation | Includes |
|---|---|
| `pip install simplutils` | Core utilities |
| `pip install "simplutils[files]"` | Pillow and pypdf for image and PDF tools |
| `pip install "simplutils[extras]"` | PyYAML and segno for YAML and QR functionality |
| `pip install "simplutils[ui]"` | NiceGUI local web interface |
| `pip install "simplutils[all]"` | All optional features |

Install only what you need, or get everything:

```bash
python -m pip install "simplutils[all]"
```

### Verify installation

```bash
simplutils --version
simplutils list
```

**Windows users:** If `simplutils` is not recognized, try:

```powershell
python -m simplutils --version
```

For isolated CLI installation, you can also use:

```bash
pipx install "simplutils[all]"
```

---

## AI / LLM capabilities

` simplutils` includes three optional AI-powered utilities:

| Utility | Description |
|---|---|
| `ai-summarize` | Summarize text in brief, bullet, or detailed formats |
| `ai-extract-json` | Extract specified fields into structured JSON |
| `ai-classify` | Classify text using your own labels |

### Local AI with Ollama

Ollama is the default provider.

```bash
ollama pull llama3.2
```

Then:

```bash
simplutils ai-summarize -f article.txt --style bullets

simplutils ai-extract-json -f invoice.txt --fields vendor,total,date

simplutils ai-classify -f feedback.txt --labels positive,neutral,negative
```

### OpenAI-compatible providers

You can also configure an OpenAI-compatible endpoint.

PowerShell:

```powershell
$env:SIMPLUTILS_AI_API_KEY = "your-api-key"

simplutils ai-summarize -f article.txt --provider openai --model gpt-4o-mini
```

Linux / macOS:

```bash
export SIMPLUTILS_AI_API_KEY="your-api-key"

simplutils ai-summarize -f article.txt --provider openai --model gpt-4o-mini
```

You can configure a custom API base URL using `SIMPLUTILS_AI_BASE_URL`.

**Privacy note:** AI requests are made only when you explicitly invoke an AI utility. Ollama uses a local endpoint by default. Remote providers receive the input text you submit, so review their data-handling policies before sending sensitive information.

---

## Privacy and local-first processing

Privacy was an important consideration while building this package.

- Regular utilities process data locally.
- The package does not automatically upload your files.
- AI utilities make network requests only when invoked.
- Logs record metadata rather than the text or file contents being processed.
- Sensitive values such as HMAC keys are hidden in logs.

### PII detection and redaction

The PII utilities can identify and redact common sensitive information, including:

- Email addresses
- Phone numbers
- IP addresses
- Credit card numbers
- IBANs
- Aadhaar numbers
- PAN numbers
- SSNs
- Password assignments
- Bearer tokens and JWTs
- Common API keys and credentials

Example:

```bash
echo "Contact priya@example.com or +91 98765 43210" | simplutils pii-redact
```

Output:

```text
Contact [EMAIL] or [PHONE]
```

Available redaction modes:

| Mode | Behavior |
|---|---|
| `label` | Replace values with labels such as `[EMAIL]` |
| `mask` | Mask sensitive values |
| `hash` | Replace values with consistent tokens within one run |

**Important:** PII detection is heuristic, not a guarantee. It may miss sensitive information or produce false positives. Always review the output before sharing sensitive data.

---

## Real-world workflows

### Clean application logs before sharing

```bash
simplutils pii-scan -f app.log
simplutils pii-redact -f app.log -o clean.log
```

### Compare configuration files

```bash
simplutils json-diff old.json new.json
```

### Convert images into a PDF

```bash
simplutils image-to-pdf page1.jpg page2.jpg -o document.pdf
```

### Prepare JSON data from CSV exports

```bash
simplutils csv-to-json -f users.csv --infer-types -o users.json
```

### Process images for websites

```bash
simplutils image-resize hero.png --width 1600 -o resized.png

simplutils image-convert resized.png --to webp --quality 80 -o hero.webp
```

### Generate QR codes

```bash
simplutils qr-generate "https://example.com" -o qr.png
```

---

## Documentation

The documentation site provides the complete utility catalog, detailed usage instructions, copy-ready examples, and interactive browser demonstrations.

**[Explore simplutils documentation →](https://simplutils.santhanakrishnan.dev)**

Useful resources:

- [GitHub Repository](https://github.com/Santhanakrishnan2004/simpl_utils)
- [PyPI Package](https://pypi.org/project/simplutils/)
- [Documentation Website](https://simplutils.santhanakrishnan.dev)
- [Report an Issue](https://github.com/Santhanakrishnan2004/simpl_utils/issues)

---

## Contributing

Contributions, bug reports, suggestions, and practical feature ideas are welcome!

If you find a bug or have an idea that could make `simplutils` more useful, feel free to open an issue or submit a pull request.

### Development setup

```bash
git clone https://github.com/Santhanakrishnan2004/simpl_utils.git

cd simpl_utils

python -m venv .venv
```

Activate the environment and install development dependencies:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

```bash
python -m pip install -e ".[all,dev]"
```

### Run tests

```bash
python -m pytest
```

### Contribution guidelines

1. Fork the repository.
2. Create a branch for your changes.
3. Keep changes focused and follow the existing project structure.
4. Add tests for new functionality.
5. Update documentation where necessary.
6. Submit a pull request with a clear explanation of your changes.

For detailed instructions, see the repository's contribution guidelines.

---

## Project structure

```text
src/
└── simplutils/
    ├── registry.py
    ├── cli.py
    ├── interactive.py
    ├── ui.py
    ├── logs.py
    ├── textio.py
    └── tools/
        ├── encoding/
        ├── files/
        ├── images/
        ├── pdf/
        ├── security/
        └── ...

tests/
examples/
    ├── library_tour.py
    ├── cli_tour.py
    └── sample_data/
```

The command-line interface, interactive menu, and web UI use a shared tool registry. This keeps utility definitions consistent across interfaces.

---

## License

This project is licensed under the [MIT License](LICENSE).

## Built for developers, by a developer.

` simplutils` started with a simple idea: everyday developer utilities shouldn't require repeatedly writing the same snippets or installing a different package for every small task.

The goal is to make those tasks easier, more accessible, and available through one consistent toolkit.

If you find it useful, consider giving the project a ⭐ on GitHub. It helps other developers discover it!

**[⭐ Star simplutils on GitHub](https://github.com/Santhanakrishnan2004/simpl_utils)**

[GitHub](https://github.com/Santhanakrishnan2004/simpl_utils) · [PyPI](https://pypi.org/project/simplutils/) · [Documentation](https://simplutils.santhanakrishnan.dev)
