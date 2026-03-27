# Stage 1: Builder
# reliable-base-image
FROM python:3.11-slim AS builder

# Prevent Python from writing pyc files and buffering stdout
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies if needed (psycopg2-binary usually doesn't need build-essential, but good practice for builder)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Stage 2: Runner
FROM python:3.11-slim AS runner

WORKDIR /app

# Install runtime libs for postgres if needed (libpq)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 && \
    rm -rf /var/lib/apt/lists/*

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

# Create a non-root user
RUN useradd -m -u 1000 appuser
USER appuser

# Copy application code
COPY . .

# Expose the port (Cloud Run ignores this, but good for documentation)
EXPOSE 8080

# Start command
# Cloud Run injects the PORT environment variable, uvicorn needs to use it.
# We use the shell form to expand $PORT
CMD uvicorn app:app --host 0.0.0.0 --port $PORT
