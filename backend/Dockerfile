FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MOBILE_DB=/data/mobile.sqlite3 MOBILE_CATALOG=/data/catalog.json
WORKDIR /opt/kod
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && useradd --system --uid 10001 --create-home kod \
    && mkdir /data && chown kod:kod /data
COPY backend/*.py backend/
COPY app/src/main/assets/bundle.json app/src/main/assets/bundle.json
COPY app/src/main/assets/site app/src/main/assets/site
USER kod
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080"]
