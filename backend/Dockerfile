# Build stage
FROM python:3.14-slim-trixie AS builder

WORKDIR /build

# Install build dependencies for psycopg and bcrypt
RUN apk add --no-cache \
    gcc \
    musl-dev \
    postgresql-dev \
    libffi-dev \
    openssl-dev

# Copy requirements and install wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --user \
    --no-warn-script-location \
    --disable-pip-version-check \
    -r requirements.txt

# Runtime stage
FROM python:3.14-alpine

WORKDIR /app

# Install runtime dependencies only
RUN apk add --no-cache \
    postgresql-libs \
    libffi \
    openssl \
    curl

# Create non-root user for security
RUN addgroup -S appgroup && \
    adduser -S appuser -G appgroup

# Copy Python packages from builder
COPY --from=builder --chown=appuser:appgroup /root/.local /home/appuser/.local

# Copy application code
COPY --chown=appuser:appgroup . .

# Update PATH to use user's local packages
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_INPUT=1

# Create log and storage directories with correct permissions
RUN mkdir -p /app/logs /app/storage && \
    chown -R appuser:appgroup /app/logs /app/storage && \
    chmod -R 755 /app/logs /app/storage

USER appuser

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health || exit 1

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
