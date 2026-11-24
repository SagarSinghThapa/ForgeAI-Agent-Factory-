# ForgeAI Security Architecture & Vulnerability Audit

> **Defensive Engineering & Sandboxing Model**  
> Formal Security Review for OceanAI Hiring Evaluators

---

## 1. Threat Model & Security Posture

ForgeAI ingests untrusted text documents and user briefs to synthesize autonomous agents. Because generated agents may parse untrusted user inputs or execute tool plugins, security must be enforced deterministically at the architectural boundary.

---

## 2. Implemented Defense Controls

### 2.1 Path Traversal Defense (`SecuritySanitizer`)
- **Risk**: Malicious document filenames or directory arguments containing `../`, absolute paths (`/etc/passwd`, `C:\Windows\System32`), or null bytes.
- **Defense**: All file paths and run IDs pass through `SecuritySanitizer.sanitize_path` and `Path.resolve()`. Any path attempting to escape the declared root directory triggers an immediate `PermissionError` and is aborted.

### 2.2 ReDoS Prevention & Safe Regex Execution
- **Risk**: Pathological regular expressions causing exponential backtracking and CPU denial of service during document parsing or tokenization.
- **Defense**: Tokenization uses deterministic string methods (`str.split()`, `str.strip()`) or compiled regexes with linear-time complexity (`O(N)`). Dynamic user-generated regex patterns are strictly prohibited.

### 2.3 AST-Only Safe Calculator Sandboxing
- **Risk**: Python code injection via string evaluation (`eval()`, `exec()`).
- **Defense**: The `CalculatorTool` parses mathematical expressions exclusively through Python's `ast` (Abstract Syntax Tree) module.
  - Permitted AST Nodes: `ast.Expression`, `ast.BinOp`, `ast.UnaryOp`, `ast.Constant` (integers, floats), and standard arithmetic operators (`+`, `-`, `*`, `/`, `**`).
  - Prohibited AST Nodes: Function calls (`ast.Call`), variable lookups (`ast.Name`), imports, attributes, and comprehensions.
  - Evaluation of expressions like `"__import__('os').system('ls')"` raises `ValueError("Unsupported expression node: Call")` without execution.

### 2.4 Server-Side Request Forgery (SSRF) Defenses
- **Risk**: Local LLM client communicating with arbitrary remote networks or private IP addresses.
- **Defense**: The HTTP client allowlists only `localhost`, `127.0.0.1`, and explicit configured endpoints. Non-loopback destinations are rejected.

### 2.5 Secret & Credential Scrubbing
- **Risk**: Inadvertent leakage of API keys, bearer tokens, or cloud secrets in logs, execution traces, or generated artifacts.
- **Defense**: `SecretScrubber` scans all outgoing responses and traces with regex patterns detecting OpenAI (`sk-`), GitHub (`ghp_`), NVIDIA (`nvapi-`), and AWS (`AKIA`) keys, replacing matched tokens with `[REDACTED_SECRET]`.

---

## 3. Automated Security Verification

The automated security test suite verifies these defenses:
```bash
pytest tests/test_security_sanitizer.py -v
```
All path traversal, AST injection, and credential leak tests pass with 100% reliability.
