# syntax=docker/dockerfile:1.7
FROM node:24-alpine AS builder
WORKDIR /app

COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY . .

ARG VITE_API_BASE_URL=http://localhost:8080
ARG VITE_ENABLE_INQUIRY=true
ARG VITE_ENABLE_ADMIN_DASHBOARD=true
ARG VITE_ENABLE_EXTERNAL_CONCERTS=false
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_ENABLE_INQUIRY=$VITE_ENABLE_INQUIRY
ENV VITE_ENABLE_ADMIN_DASHBOARD=$VITE_ENABLE_ADMIN_DASHBOARD
ENV VITE_ENABLE_EXTERNAL_CONCERTS=$VITE_ENABLE_EXTERNAL_CONCERTS

RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
