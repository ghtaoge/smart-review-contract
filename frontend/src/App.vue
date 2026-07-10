<!--
  @fileoverview 根组件
  @description 智能合同审核前端系统的 Vue 根组件，
    仅包含 router-view 作为页面渲染出口，
    所有页面视图由 Vue Router 动态切换。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 路由视图出口：根据当前路由渲染对应页面组件 -->
  <router-view />
</template>

<script setup lang="ts">
/**
 * 根组件无需额外逻辑，
 * 所有状态管理与业务逻辑由各页面视图和 Pinia Store 承担。
 * router-view 作为路由出口，自动渲染匹配的页面组件。
 */
</script>
