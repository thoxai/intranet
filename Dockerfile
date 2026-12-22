FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY .streamlit/ ./.streamlit/
COPY Home.py ./
COPY pages/ ./pages/
COPY src/ ./src/
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["python", "-m", "streamlit", "run", "Home.py", \
     "--server.port=8000", \
     "--server.address=0.0.0.0", \
     "--server.baseUrlPath=/intranet", \
     "--server.headless=true"]
