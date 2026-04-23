# Stage 1: Build frontend assets
FROM node:20-alpine AS frontend-builder

WORKDIR /app
COPY ./package.json ./package-lock.json ./
RUN npm ci
COPY ./ ./
RUN npm run build   # результат в /app/dist

# Stage 2: Serve with Nginx
FROM nginxinc/nginx-unprivileged:alpine-slim

# Copy built frontend assets to Nginx's default html directory
COPY --from=frontend-builder /app/dist /usr/share/nginx/html

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -qO- http://localhost:8080/health || exit 1

EXPOSE 8080 8443
CMD ["nginx", "-g", "daemon off;"]