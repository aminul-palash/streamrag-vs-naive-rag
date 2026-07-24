FROM python:3.12-slim

WORKDIR /app

# Install deps first for layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the embedding model into the image so first request is fast/offline.
COPY backend ./backend
RUN python -c "from backend.embeddings import warm_up; warm_up()"

COPY data ./data
COPY frontend ./frontend

EXPOSE 8000
# GROQ_API_KEY is passed at runtime: docker run -e GROQ_API_KEY=... -p 8000:8000 <image>
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000"]
