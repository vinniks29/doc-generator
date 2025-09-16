FROM python:3.11-slim

# System deps for OCR & PDF rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-eng \
    poppler-utils \    libglib2.0-0 libgl1 \  && rm -rf /var/lib/apt/lists/*

# Python deps
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App
COPY app.py .

# Env defaults
ENV PORT=8080 \    PYTHONUNBUFFERED=1 \    MIN_PDF_TEXT_CHARS=100 \    MAX_PAGES_OCR=5

EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
