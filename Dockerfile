# 1. Use an official lightweight Python runtime
FROM python:3.13-slim

# 2. Set environment variables to optimize Python AND explicitly set the binary PATH
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/root/.local/bin:/usr/local/bin:${PATH}"

# 3. Set the working directory
WORKDIR /app

# 4. Install essential system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 5. Copy requirements asset
COPY requirements.txt .

# 6. Install package dependencies
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Hardening Layer: Install execution utilities directly into the environment layer
RUN pip install --no-cache-dir --upgrade uvicorn fastapi streamlit pytest httpx

# 7. Copy your application assets preserving folders cleanly
COPY . .

# Copy entrypoint script and grant execution permissions
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# 8. Inform Docker that the container listens on ports for both tools
EXPOSE 8000
EXPOSE 8501

ENTRYPOINT ["./entrypoint.sh"]

# Fallback runner command
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]