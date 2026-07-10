# Vue 3 前端 Dockerfile — 多阶段构建
#
# 阶段1: build — 编译 Vue 3 合同审核前端应用
# 阶段2: serve — Nginx 生产环境部署
#
# SSE 流式接口需要 Nginx 关闭缓冲配置，确保合同审核实时推送

# ── 阶段1：编译 ──
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

# ── 阶段2：Nginx 生产部署 ──
FROM nginx:alpine AS serve

# 复制编译产物到 Nginx 默认静态文件目录
COPY --from=build /app/dist /usr/share/nginx/html

# Nginx 配置 — 支持前端路由 + SSE 反向代理
# /api 路径代理到后端服务，/stream 路径代理 SSE 流式接口
# 其他路径返回前端静态文件
RUN cat > /etc/nginx/conf.d/default.conf << 'NGINX_EOF'
server {
    listen 80;
    server_name localhost;
    root /usr/share/nginx/html;
    index index.html;

    # 前端路由 — Vue Router history mode
    # 所有非文件路径都返回 index.html，由 Vue Router 处理
    location / {
        try_files $uri $uri/ /index.html;
    }

    # API 反向代理 — 转发到后端 FastAPI
    # SSE 流式需要关闭缓冲，确保实时推送
    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_cache_bmp off;

        # SSE 关键配置 — 禁止 Nginx 缓冲响应
        # 否则合同审核 SSE token 事件会被延迟推送，影响实时体验
        proxy_buffering off;
        proxy_read_timeout 86400s;
        chunked_transfer_encoding on;
    }

    # SSE 流式接口代理 — 合同审核实时进度推送
    # /stream/contract-review 端点需要更长的超时时间
    location /stream/ {
        proxy_pass http://backend:8000/stream/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;

        # SSE 关键配置 — 禁止缓冲，确保实时推送
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 86400s;
        chunked_transfer_encoding on;
    }
}
NGINX_EOF

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
