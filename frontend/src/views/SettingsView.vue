<!--
  @fileoverview 设置页面
  @description 智能合同审核系统的设置页面，
    提供 LLM（大语言模型）供应商选择配置，
    用户可选择不同的 AI 服务提供商作为合同审核引擎的后端。
    包含供应商列表展示、配置参数输入和保存功能。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 设置页面容器 -->
  <div class="settings-page">
    <!-- 顶部导航栏 -->
    <nav class="settings-nav">
      <h2 class="nav-title">系统设置</h2>
      <div class="nav-actions">
        <button class="nav-btn" @click="goToReview">&#8592; 返回审核</button>
      </div>
    </nav>

    <!-- 设置内容区域 -->
    <div class="settings-content">
      <!-- LLM 供应商选择卡片 -->
      <div class="settings-card card">
        <h3 class="card-title">LLM 供应商配置</h3>
        <p class="card-description">
          选择合同审核流程使用的 AI 大语言模型供应商，
          不同供应商的法律推理能力和合规审查深度可能有差异。
        </p>

        <!-- 供应商选择列表 -->
        <div class="provider-list">
          <!-- 遍历可选的 LLM 供应商 -->
          <div
            v-for="provider in providers"
            :key="provider.id"
            :class="['provider-item', { active: selectedProvider === provider.id }]"
            @click="selectProvider(provider.id)"
          >
            <!-- 供应商图标 -->
            <div class="provider-icon">{{ provider.icon }}</div>
            <!-- 供应商信息 -->
            <div class="provider-info">
              <h4 class="provider-name">{{ provider.name }}</h4>
              <p class="provider-desc">{{ provider.description }}</p>
            </div>
            <!-- 选中标记 -->
            <div v-if="selectedProvider === provider.id" class="provider-check">&#10003;</div>
          </div>
        </div>
      </div>

      <!-- API 密钥配置卡片 -->
      <div class="settings-card card">
        <h3 class="card-title">API 密钥配置</h3>
        <p class="card-description">
          配置所选 LLM 供应商的 API 密钥，
          密钥将安全存储在本地，不会上传至第三方服务。
        </p>

        <!-- API 密钥输入 -->
        <div class="form-group">
          <label class="form-label" for="apiKey">API 密钥</label>
          <div class="api-key-input-wrapper">
            <input
              id="apiKey"
              v-model="apiKey"
              type="password"
              class="form-input"
              placeholder="请输入 API 密钥"
              autocomplete="off"
            />
            <!-- 密钥可见性切换按钮 -->
            <button class="toggle-visibility" @click="toggleKeyVisibility">
              {{ keyVisible ? '隐藏' : '显示' }}
            </button>
          </div>
        </div>

        <!-- API 地址（自定义供应商时可修改） -->
        <div class="form-group">
          <label class="form-label" for="apiEndpoint">API 地址</label>
          <input
            id="apiEndpoint"
            v-model="apiEndpoint"
            type="text"
            class="form-input"
            placeholder="API 服务端点 URL"
          />
        </div>
      </div>

      <!-- 审核参数配置卡片 -->
      <div class="settings-card card">
        <h3 class="card-title">审核参数</h3>
        <p class="card-description">
          调整合同审核流程的运行参数，影响 AI 审核的深度和速度。
        </p>

        <!-- 最大迭代轮次 -->
        <div class="form-group">
          <label class="form-label" for="maxIterations">最大迭代轮次</label>
          <input
            id="maxIterations"
            v-model.number="maxIterations"
            type="number"
            class="form-input"
            min="1"
            max="20"
          />
          <span class="form-hint">AI 合同审核流程的最大执行轮次（1-20）</span>
        </div>

        <!-- 温度参数 -->
        <div class="form-group">
          <label class="form-label" for="temperature">温度参数</label>
          <input
            id="temperature"
            v-model.number="temperature"
            type="number"
            class="form-input"
            min="0"
            max="2"
            step="0.1"
          />
          <span class="form-hint">控制 AI 输出的随机性（0-2，越低越确定，合同审核建议低温度）</span>
        </div>
      </div>

      <!-- 保存按钮 -->
      <div class="settings-actions">
        <button class="btn-primary save-btn" @click="saveSettings">
          保存设置
        </button>
        <!-- 重置按钮 -->
        <button class="reset-btn" @click="resetSettings">
          重置为默认
        </button>
      </div>

      <!-- 保存成功提示 -->
      <div v-if="saveSuccess" class="save-success">
        &#10003; 设置已保存
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 设置页面逻辑
 *
 * - 管理 LLM 供应商选择、API 密钥配置、审核参数调整
 * - 设置数据保存至 localStorage，下次加载时自动恢复
 * - API 密钥以密码形式存储，支持显示/隐藏切换
 */

import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'

/** Vue Router 实例 */
const router = useRouter()

/** LLM 供应商定义列表（合同审核场景推荐的模型） */
const providers = ref([
  {
    id: 'openai',
    name: 'OpenAI',
    description: 'GPT-4 等模型，法律推理能力强，适合复杂合同分析',
    icon: '&#129302;',
  },
  {
    id: 'deepseek',
    name: 'DeepSeek',
    description: 'DeepSeek-V3 等模型，中文法律条款理解出色，性价比高',
    icon: '&#128270;',
  },
  {
    id: 'zhipu',
    name: '智谱 AI',
    description: 'GLM-4 等模型，国产模型，中文合同合规审查能力强',
    icon: '&#127775;',
  },
  {
    id: 'custom',
    name: '自定义',
    description: '使用自定义的 OpenAI-compatible API 服务',
    icon: '&#128736;',
  },
])

/** 当前选中的 LLM 供应商 */
const selectedProvider = ref<string>('deepseek')

/** API 密钥 */
const apiKey = ref<string>('')

/** API 服务端点 URL */
const apiEndpoint = ref<string>('')

/** 密钥是否可见 */
const keyVisible = ref<boolean>(false)

/** 最大迭代轮次 */
const maxIterations = ref<number>(5)

/** 温度参数（合同审核建议使用低温度，确保分析稳定） */
const temperature = ref<number>(0.1)

/** 保存成功提示状态 */
const saveSuccess = ref<boolean>(false)

/**
 * 页面加载时恢复保存的设置
 */
onMounted(() => {
  const savedSettings = localStorage.getItem('review_settings')
  if (savedSettings) {
    try {
      const settings = JSON.parse(savedSettings)
      selectedProvider.value = settings.selectedProvider || 'deepseek'
      apiKey.value = settings.apiKey || ''
      apiEndpoint.value = settings.apiEndpoint || ''
      maxIterations.value = settings.maxIterations || 5
      temperature.value = settings.temperature || 0.1
    } catch {
      /** 设置数据解析失败，使用默认值 */
    }
  }
})

/**
 * 选择 LLM 供应商
 *
 * @param providerId - 供应商标识
 */
function selectProvider(providerId: string): void {
  selectedProvider.value = providerId
  /** 根据供应商自动填充默认 API 地址 */
  const endpoints: Record<string, string> = {
    openai: 'https://api.openai.com/v1',
    deepseek: 'https://api.deepseek.com/v1',
    zhipu: 'https://open.bigmodel.cn/api/paas/v4',
    custom: '',
  }
  apiEndpoint.value = endpoints[providerId] || ''
}

/**
 * 切换 API 密钥可见性
 */
function toggleKeyVisibility(): void {
  keyVisible.value = !keyVisible.value
  /** 动态切换 input type */
  const inputEl = document.getElementById('apiKey') as HTMLInputElement
  if (inputEl) {
    inputEl.type = keyVisible.value ? 'text' : 'password'
  }
}

/**
 * 保存设置
 *
 * 将当前配置保存至 localStorage 持久化。
 */
function saveSettings(): void {
  const settings = {
    selectedProvider: selectedProvider.value,
    apiKey: apiKey.value,
    apiEndpoint: apiEndpoint.value,
    maxIterations: maxIterations.value,
    temperature: temperature.value,
  }
  localStorage.setItem('review_settings', JSON.stringify(settings))

  /** 显示保存成功提示 */
  saveSuccess.value = true
  setTimeout(() => {
    saveSuccess.value = false
  }, 3000)
}

/**
 * 重置设置为默认值
 */
function resetSettings(): void {
  selectedProvider.value = 'deepseek'
  apiKey.value = ''
  apiEndpoint.value = 'https://api.deepseek.com/v1'
  maxIterations.value = 5
  temperature.value = 0.1
}

/**
 * 跳转至审核主页
 */
function goToReview(): void {
  router.push('/review')
}
</script>

<style scoped>
/* 设置页面 */
.settings-page {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  height: 100vh;
  padding: var(--spacing-md);
  background-color: var(--color-bg-primary);
}

/* 顶部导航栏 */
.settings-nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--spacing-md);
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-lg);
}

.nav-title {
  font-size: var(--font-size-xl);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

/* 设置内容区域 */
.settings-content {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  overflow-y: auto;
  max-width: 600px;
  margin: 0 auto;
  width: 100%;
}

/* 设置卡片 */
.settings-card {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

.card-title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

.card-description {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.6;
}

/* 供应商列表 */
.provider-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-sm);
}

/* 供应商条目 */
.provider-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background-color: var(--color-bg-tertiary);
  border: 2px solid var(--color-border);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all var(--transition-fast);
}

.provider-item:hover {
  border-color: var(--color-info);
  background-color: var(--color-bg-hover);
}

.provider-item.active {
  border-color: var(--color-info);
  background-color: rgba(93, 173, 226, 0.1);
}

/* 供应商图标 */
.provider-icon {
  font-size: 24px;
  width: 40px;
  text-align: center;
}

/* 供应商信息 */
.provider-info {
  flex: 1;
}

.provider-name {
  font-size: var(--font-size-base);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0 0 var(--spacing-xs) 0;
}

.provider-desc {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  margin: 0;
}

/* 选中标记 */
.provider-check {
  color: var(--color-info);
  font-size: 20px;
  font-weight: 700;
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

/* API 密钥输入包装器 */
.api-key-input-wrapper {
  display: flex;
  gap: var(--spacing-sm);
}

.api-key-input-wrapper .form-input {
  flex: 1;
}

.toggle-visibility {
  padding: var(--spacing-xs) var(--spacing-md);
  font-size: var(--font-size-sm);
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-secondary);
  min-width: 60px;
}

/* 表单提示 */
.form-hint {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 操作按钮 */
.settings-actions {
  display: flex;
  gap: var(--spacing-md);
  justify-content: flex-end;
}

.save-btn {
  min-width: 120px;
  padding: var(--spacing-sm) var(--spacing-lg);
}

.reset-btn {
  padding: var(--spacing-sm) var(--spacing-lg);
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-secondary);
}

/* 保存成功提示 */
.save-success {
  padding: var(--spacing-sm);
  background-color: rgba(46, 204, 113, 0.1);
  border: 1px solid var(--color-success);
  border-radius: var(--radius-md);
  color: var(--color-success);
  font-size: var(--font-size-base);
  text-align: center;
}
</style>
