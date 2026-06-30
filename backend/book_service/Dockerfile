# Stage 1: Builder
FROM python:3.12-slim AS builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /sbin/nologin appuser

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /home/appuser/.local
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONPATH=/home/appuser/.local/lib/python3.12/site-packages:/app:$PYTHONPATH

# Copy application code into a proper package directory
COPY . ./book_service/

# Make entrypoint accessible from workdir
RUN cp book_service/entrypoint.sh . && chmod +x entrypoint.sh

# Switch to non-root user
USER appuser

# Expose FastAPI port and gRPC port
EXPOSE 8001 50051

# Run migrations then start the service
CMD ["./entrypoint.sh"]
