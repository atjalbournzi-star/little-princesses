# Multi-stage build: Vite SPA + Nginx API Gateway
FROM node:20-alpine AS builder

WORKDIR /web
COPY apps/web-erp/package*.json ./
RUN npm ci
COPY apps/web-erp/ ./
RUN npm run build

FROM nginx:1.27-alpine

RUN rm -f /etc/nginx/conf.d/default.conf
COPY infra/nginx/erp-gateway.conf /etc/nginx/conf.d/erp-gateway.conf
COPY --from=builder /web/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
