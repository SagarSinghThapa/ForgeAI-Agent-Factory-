import subprocess
import re

patterns = [
    r'(?i)api[_-]?key\s*[:=]\s*[\'"][a-zA-Z0-9_\-]{16,}[\'"]',
    r'(?i)secret\s*[:=]\s*[\'"][a-zA-Z0-9_\-]{16,}[\'"]',
    r'(?i)password\s*[:=]\s*[\'"][a-zA-Z0-9_\-]{8,}[\'"]',
    r'-----BEGIN (?:RSA )?PRIVATE KEY-----',
    r'ghp_[a-zA-Z0-9]{36}',
    r'sk-[a-zA-Z0-9]{32,}'
]

diff = subprocess.check_output(['git', 'diff'], text=True, encoding='utf-8', errors='ignore')
findings = []
for p in patterns:
    matches = re.findall(p, diff)
    if matches:
        findings.extend(matches)

print("Secret findings in git diff:", findings)
assert len(findings) == 0, f"Found potential secrets: {findings}"
print("Secret scan PASSED: 0 secrets detected.")
