# Built from the project root (see docker-compose.yml), so it can reach frontend/ and server/.

# Stage 1: build the React app.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

# Stage 2: the wiki server, which also serves the built React app.
FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server/resident_expert ./resident_expert
COPY samples ./samples
COPY --from=web /web/dist ./web_dist

# The wiki's git repository and state store live on a persistent volume.
VOLUME /data
ENV RESIDENTEXPERT_DATA_DIR=/data
ENV RESIDENTEXPERT_WEB_DIST=/app/web_dist
ENV RESIDENTEXPERT_SAMPLES_DIR=/app/samples
EXPOSE 8000

CMD ["python", "-m", "resident_expert.server"]
