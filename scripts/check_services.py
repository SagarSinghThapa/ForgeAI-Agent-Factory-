import urllib.request
import json
import sys

print("--- Service Health Check ---")
try:
    with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=5) as res:
        data = json.loads(res.read().decode())
        print("FastAPI Health:", data)
except Exception as e:
    print("FastAPI Health Error:", e)

try:
    with urllib.request.urlopen("http://127.0.0.1:8000/api/runs", timeout=5) as res:
        runs = json.loads(res.read().decode())
        print(f"FastAPI Runs: {len(runs)} found")
        for r in runs:
            print(f"  • {r.get('run_id')}: readiness={r.get('readiness_verdict')}, dev={r.get('dev_pass_rate')}, held_out={r.get('held_out_pass_rate')}")
except Exception as e:
    print("FastAPI Runs Error:", e)

try:
    with urllib.request.urlopen("http://localhost:3000", timeout=5) as res:
        print("Next.js Status Code:", res.getcode())
except Exception as e:
    print("Next.js Error:", e)

try:
    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as res:
        tags = json.loads(res.read().decode())
        names = [m.get("name") for m in tags.get("models", [])]
        print(f"Ollama Status: Online with models: {names}")
except Exception as e:
    print("Ollama Error:", e)
