FROM python:3.11-slim AS backend
WORKDIR /app
COPY backend-py/requirements.txt ./backend-py/
RUN pip install --no-cache-dir -r backend-py/requirements.txt
COPY backend-py/ ./backend-py/
EXPOSE 3001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3001"]

FROM node:22-alpine AS frontend-build
WORKDIR /app
COPY frontend/package*.json ./frontend/
RUN cd frontend && npm ci
COPY frontend/ ./frontend/
RUN cd frontend && npm run build

FROM backend AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends nginx \
 && rm -rf /var/lib/apt/lists/*
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80 3001
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
