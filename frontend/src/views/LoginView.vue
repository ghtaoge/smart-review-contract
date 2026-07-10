<!--
  @fileoverview 登录/注册页面
  @description 智能合同审核系统的登录与注册页面，
    支持登录/注册模式切换，包含用户名、密码、邮箱（注册时）输入框，
    使用 auth store 管理认证状态，登录成功后自动跳转至审核主页。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 登录/注册页面容器 -->
  <div class="login-page">
    <!-- 认证表单卡片 -->
    <div class="login-card card">
      <!-- 页面标题 -->
      <h2 class="login-title">智能合同审核</h2>
      <!-- 副标题 -->
      <p class="login-subtitle">AI 驱动的合同法律合规审核平台</p>

      <!-- 模式切换标签 -->
      <div class="mode-switch">
        <!-- 登录标签 -->
        <button
          :class="['switch-tab', { active: mode === 'login' }]"
          @click="mode = 'login'"
        >
          登录
        </button>
        <!-- 注册标签 -->
        <button
          :class="['switch-tab', { active: mode === 'register' }]"
          @click="mode = 'register'"
        >
          注册
        </button>
      </div>

      <!-- 表单区域 -->
      <form class="login-form" @submit.prevent="onSubmit">
        <!-- 用户名输入 -->
        <div class="form-group">
          <label class="form-label" for="username">用户名</label>
          <input
            id="username"
            v-model="username"
            type="text"
            class="form-input"
            placeholder="请输入用户名"
            required
            autocomplete="username"
          />
        </div>

        <!-- 密码输入 -->
        <div class="form-group">
          <label class="form-label" for="password">密码</label>
          <input
            id="password"
            v-model="password"
            type="password"
            class="form-input"
            placeholder="请输入密码"
            required
            autocomplete="current-password"
          />
        </div>

        <!-- 邮箱输入（仅注册模式） -->
        <div v-if="mode === 'register'" class="form-group">
          <label class="form-label" for="email">邮箱</label>
          <input
            id="email"
            v-model="email"
            type="email"
            class="form-input"
            placeholder="请输入邮箱地址"
            required
            autocomplete="email"
          />
        </div>

        <!-- 错误信息展示 -->
        <div v-if="errorMessage" class="form-error">
          <span class="error-icon">&#9888;</span>
          {{ errorMessage }}
        </div>

        <!-- 提交按钮 -->
        <button
          type="submit"
          class="btn-primary submit-btn"
          :disabled="loading"
        >
          {{ loading ? '处理中...' : (mode === 'login' ? '登录' : '注册') }}
        </button>
      </form>

      <!-- 底部提示文字 -->
      <p class="login-footer">
        {{ mode === 'login' ? '没有账号？' : '已有账号？' }}
        <button class="footer-link" @click="toggleMode">
          {{ mode === 'login' ? '注册新账号' : '返回登录' }}
        </button>
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 登录/注册页面逻辑
 *
 * - 支持登录/注册两种模式切换
 * - 使用 auth store 执行认证操作
 * - 登录/注册成功后自动跳转至审核主页（或原始目标页面）
 * - 错误信息从 auth store 读取并展示
 */

import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

/** Vue Router 实例 */
const router = useRouter()
/** 当前路由信息（用于获取登录后回跳路径） */
const route = useRoute()
/** 认证状态 Store */
const authStore = useAuthStore()

/** 当前模式：login 或 register */
const mode = ref<'login' | 'register'>('login')

/** 用户名输入值 */
const username = ref<string>('')

/** 密码输入值 */
const password = ref<string>('')

/** 邮箱输入值（仅注册模式） */
const email = ref<string>('')

/** 异步操作加载状态 */
const loading = computed(() => authStore.loading)

/** 错误信息 */
const errorMessage = computed(() => authStore.error)

/**
 * 切换登录/注册模式
 */
function toggleMode(): void {
  mode.value = mode.value === 'login' ? 'register' : 'login'
  /** 切换模式时清除错误信息 */
  authStore.clearError()
}

/**
 * 表单提交处理
 *
 * 根据当前模式调用 auth store 的 login 或 register 方法，
 * 成功后跳转至原始目标页面或审核主页。
 */
async function onSubmit(): Promise<void> {
  try {
    if (mode.value === 'login') {
      await authStore.login(username.value, password.value)
    } else {
      await authStore.register(username.value, password.value, email.value)
    }

    /** 登录/注册成功：跳转至目标页面或审核主页 */
    const redirect = (route.query.redirect as string) || '/review'
    router.push(redirect)
  } catch {
    /** 错误信息已由 auth store 处理，此处仅阻止表单默认行为 */
  }
}
</script>

<style scoped>
/* 登录页面：全屏居中 */
.login-page {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100vh;
  background-color: var(--color-bg-primary);
}

/* 登录卡片 */
.login-card {
  width: 400px;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-lg);
  padding: var(--spacing-xl);
}

/* 标题 */
.login-title {
  font-size: var(--font-size-2xl);
  font-weight: 700;
  color: var(--color-text-primary);
  text-align: center;
  margin: 0;
}

.login-subtitle {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  text-align: center;
}

/* 模式切换标签 */
.mode-switch {
  display: flex;
  gap: 0;
  border-radius: var(--radius-md);
  overflow: hidden;
  border: 1px solid var(--color-border);
}

.switch-tab {
  flex: 1;
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-secondary);
  font-size: var(--font-size-base);
  border: none;
  border-radius: 0;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.switch-tab.active {
  background-color: var(--color-info);
  color: #ffffff;
}

/* 表单 */
.login-form {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 表单组 */
.form-group {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.form-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
}

.form-input {
  padding: var(--spacing-sm) var(--spacing-md);
}

/* 错误信息 */
.form-error {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-sm);
  background-color: rgba(231, 76, 60, 0.1);
  border: 1px solid var(--color-error);
  border-radius: var(--radius-md);
  color: var(--color-error);
  font-size: var(--font-size-sm);
}

.error-icon {
  font-size: 16px;
}

/* 提交按钮 */
.submit-btn {
  width: 100%;
  padding: var(--spacing-md);
  font-size: var(--font-size-lg);
  font-weight: 600;
}

.submit-btn:disabled {
  opacity: 0.5;
}

/* 底部提示 */
.login-footer {
  text-align: center;
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

.footer-link {
  background: transparent;
  border: none;
  color: var(--color-text-link);
  cursor: pointer;
  font-size: var(--font-size-sm);
  padding: 0;
}

.footer-link:hover {
  color: var(--color-info);
}
</style>
