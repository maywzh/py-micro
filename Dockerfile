# Multi-stage Dockerfile for py-micro

# Build stage
FROM python:3.11-slim as builder

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Create and set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
COPY setup.py .
COPY README.md .

# Install py-micro with all optional dependencies
RUN pip install --upgrade pip setuptools wheel
RUN pip install -r requirements.txt

# Copy source code
COPY py_micro/ ./py_micro/

# Install py-micro in development mode
RUN pip install -e ".[all]"

# Production stage
FROM python:3.11-slim as production

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Create non-root user
RUN groupadd -r pymicro && useradd -r -g pymicro pymicro

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create and set working directory
WORKDIR /app

# Copy application code
COPY --from=builder /app/py_micro ./py_micro
COPY examples/ ./examples/
COPY --chown=pymicro:pymicro . .

# Create directories for logs and data
RUN mkdir -p /app/logs /app/data && \
    chown -R pymicro:pymicro /app

# Switch to non-root user
USER pymicro

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import py_micro; print('py-micro is healthy')" || exit 1

# Default command
CMD ["python", "-m", "py_micro.cmd.cli", "--help"]

# Development stage
FROM production as development

# Switch back to root for development tools
USER root

# Install development dependencies
RUN pip install pytest pytest-asyncio pytest-cov black flake8 mypy

# Install additional development tools
RUN apt-get update && apt-get install -y \
    git \
    vim \
    htop \
    && rm -rf /var/lib/apt/lists/*

# Switch back to pymicro user
USER pymicro

# Default command for development
CMD ["python", "examples/complete_example.py"]

# Example service stage
FROM production as example-service

# Copy example configuration
COPY examples/config.yaml /app/config.yaml

# Expose common ports
EXPOSE 8001 8002 8080

# Run example service
CMD ["python", "examples/complete_example.py"]