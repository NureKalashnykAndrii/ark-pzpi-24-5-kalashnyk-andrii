# Збирання вебклієнта
FROM node:24.24.0-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# Готові файли роздає nginx; Node.js у кінцевий образ не потрапляє
FROM nginx:1.30.9-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080 8443
