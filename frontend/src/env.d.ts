/**
 * @fileoverview Vue 单文件组件类型声明
 * @description TypeScript 环境中 .vue 文件的模块声明，
 *   使得 TypeScript 编译器能够正确识别 Vue SFC 模块导入，
 *   避免 "Cannot find module '@/components/Xxx.vue'" 错误。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  /** Vue 组件类型，支持任意 props 和 emits 定义 */
  const component: DefineComponent<{}, {}, any>
  export default component
}
