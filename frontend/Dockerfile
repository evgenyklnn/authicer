# Build stage
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package.json package-lock.json ./

# Install dependencies with npm ci (более надежно для CI/CD)
RUN npm ci

# Copy source code
COPY . .

# Build application
RUN npm run build

# Production stage - минимальный образ только для хранения артефактов
FROM alpine:latest

# Копируем собранные файлы
COPY --from=builder /app/dist /dist

# Просто ждем - сервирование через главный nginx
CMD ["tail", "-f", "/dev/null"]
