# ─────────────────────────────────────────────────────────────────
# Dockerfile — Instagram Comment-to-DM Automation Tool
# ─────────────────────────────────────────────────────────────────

# Build stage: install dependencies into a clean layer
FROM python:3.12-slim AS builder

WORKDIR /app

# Install only production deps
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ─────────────────────────────────────────────────────────────────
# Runtime stage: lean final image
# ─────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY . .

# Create a non-root user for security
RUN addgroup --system app && adduser --system --ingroup app app \
    && chown -R app:app /app
USER app

# SQLite DB directory — writable by app user
VOLUME ["/app"]

EXPOSE 8000

# Health check (Railway / Render use this)
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
