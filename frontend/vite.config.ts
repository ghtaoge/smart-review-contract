/**
 * @fileoverview Vite 开发服务器与构建配置
 * @description 智能合同审核前端项目的 Vite 配置文件，
 *   包含开发代理（将 API 请求转发至后端 8000 端口）、
 *   Vue 3 SFC 编译插件、路径别名以及构建优化选项。
 *   SSE 流式接口代理至 /stream/contract-review 端点。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

/**
 * Vite 配置对象
 *
 * - plugins: 启用 Vue 3 单文件组件编译支持
 * - resolve.alias: 将 @ 映射到 src 目录，简化模块导入路径
 * - server.proxy: 开发模式下将 /api 和 /stream 请求代理至后端 8000 端口，
 *   避免跨域问题；合同审核 SSE 流式接口使用 /stream/contract-review
 * - server.port: 前端开发服务器默认 3000 端口
 * - build: 生产构建优化，分包策略将 Vue/Pinia 等框架代码独立打包
 */
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  server: {
    /** 前端开发服务器端口 */
    port: 3000,
    /** 自动打开浏览器 */
    open: true,
    /** CORS 配置 */
    cors: true,
    /** 开发代理规则 */
    proxy: {
      /**
       * 代理所有 /api 路径的请求至后端服务
       * 后端运行在 8000 端口，API 路径前缀为 /api
       */
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, '/api'),
      },
      /**
       * 代理 SSE 流式接口至后端服务
       * 合同审核 SSE 连接端点为 /stream/contract-review
       * SSE 连接需要长轮询支持，不重写路径
       */
      '/stream': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    /** 生产构建输出目录 */
    outDir: 'dist',
    /** 生成 sourcemap 以便于调试 */
    sourcemap: false,
    /** 分包策略：将大型依赖拆分为独立 chunk，优化首屏加载 */
    rollupOptions: {
      output: {
        manualChunks: {
          /** Vue 核心运行时 */
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          /** Axios HTTP 客户端 */
          'axios-vendor': ['axios'],
        },
      },
    },
  },
})
