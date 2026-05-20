# Stage 1: Build frontend assets
FROM node:20-alpine AS frontend-builder

ARG VITE_SPA_CLIENT_API_KEY
ARG VITE_SPA_DEVICE_KEY_ID
ENV VITE_SPA_CLIENT_API_KEY=$VITE_SPA_CLIENT_API_KEY
ENV VITE_SPA_DEVICE_KEY_ID=$VITE_SPA_DEVICE_KEY_ID

WORKDIR /app
COPY ./package.json ./package-lock.json ./
RUN npm ci
COPY ./ ./
RUN npm run build

# Stage 2: Serve with Nginx
FROM nginxinc/nginx-unprivileged:1.30-alpine-slim

COPY --from=frontend-builder /app/dist /usr/share/nginx/html

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -qO- http://localhost:8080/health || exit 1

EXPOSE 8080 8443
CMD ["nginx", "-g", "daemon off;"]
