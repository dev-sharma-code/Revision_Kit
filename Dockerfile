FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 DB_PATH=/data/revision.db OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libreoffice-impress libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-vector.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -r requirements-vector.txt
COPY backend ./backend
COPY frontend ./frontend
COPY sample ./sample
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh","-c","exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
