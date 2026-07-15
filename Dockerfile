FROM python:3.12-slim

# Usuário sem privilégios — nunca rodar bot como root.
RUN useradd --create-home --uid 1000 botuser
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p data logs && chown -R botuser:botuser /app

USER botuser

HEALTHCHECK --interval=60s --timeout=10s --retries=3 \
    CMD python healthcheck.py

CMD ["python", "-m", "bot.main"]
