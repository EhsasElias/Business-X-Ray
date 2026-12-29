FROM node:24-alpine AS web
WORKDIR /ui
COPY package*.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY src src
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home xray && mkdir data && chown xray data
COPY app.py sources.py review.py guided.py ./
COPY --from=web /ui/dist dist
USER xray
VOLUME /app/data
EXPOSE 8000
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
