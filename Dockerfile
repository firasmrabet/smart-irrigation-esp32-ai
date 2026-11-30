FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build
FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home station && mkdir /data && chown station:station /data
COPY backend/ ./backend/
COPY --from=web /web/dist ./frontend/dist
ENV DB_PATH=/data/Smart Irrigation.sqlite3 DEVICE_MODE=simulation
USER station
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
