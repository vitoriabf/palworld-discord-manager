"""Healthcheck do Docker: o bot escreve um heartbeat a cada 30s.
Se o arquivo estiver velho demais (>120s), o container é considerado doente
e o Docker o reinicia (restart: unless-stopped)."""
import os, sys, time

path = os.getenv("HEARTBEAT_PATH", "data/heartbeat")
try:
    age = time.time() - float(open(path).read().strip())
    sys.exit(0 if age < 120 else 1)
except Exception:
    sys.exit(1)
