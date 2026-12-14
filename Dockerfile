FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 JES_ACCOUNTS=1 JES_PLATFORM_DATA=/app/data/platform JES_OLLAMA_URL=http://host.docker.internal:11434
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m -u 10001 jes && mkdir -p /app/data/platform && chown -R jes:jes /app/data
COPY . .
USER jes
EXPOSE 8765
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8765"]
