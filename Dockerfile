# ---------- Stage 1: install the Python packages ----------
FROM python:3.11-slim AS builder
WORKDIR /build
# requirements-etl.txt lists only what the ETL needs (pandas, numpy). The full
# requirements.txt also installs Airflow, Spark and Kafka, which would make this image far larger.
COPY requirements-etl.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-etl.txt

# ---------- Stage 2: small runtime image ----------
FROM python:3.11-slim
WORKDIR /app

# Take only the installed packages from stage 1
COPY --from=builder /install /usr/local

# Only the code and input data the ETL needs
COPY solutions/submissions/nikunj/04_infrastructure/etl_starter.py etl_starter.py
COPY datasets/ datasets/

# Where the pipeline reads and writes (can be overridden when the container runs)
ENV DATA_DIR=/app/datasets \
    OUTPUT_DIR=/app/outputs \
    PYTHONUNBUFFERED=1

# Run the ETL automatically when the container starts
ENTRYPOINT ["python", "etl_starter.py"]
