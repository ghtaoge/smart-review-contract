<!--
  @fileoverview 消息列表组件
  @description 合同审核对话界面中的消息列表渲染组件，
    展示 AI 回复（assistant）、系统通知（system）和思考过程（thinking）消息，
    思考内容支持折叠/展开切换，便于用户查看 AI 推理过程。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 消息列表容器，自动滚动到最新消息 -->
  <div class="message-list" ref="listContainer">
    <!-- 无消息时的空状态提示 -->
    <div v-if="messages.length === 0" class="message-empty">
      <p class="empty-text">等待合同审核开始...</p>
      <p class="empty-sub">请上传合同文件并发起审核请求</p>
    </div>

    <!-- 遍历消息列表，按角色渲染不同样式 -->
    <div
      v-for="message in messages"
      :key="message.id"
      :class="['message-item', `message-${message.role}`]"
    >
      <!-- 消息角色标签 -->
      <div class="message-role">
        <span :class="['role-badge', `role-${message.role}`]">
          {{ roleLabel(message.role) }}
        </span>
        <!-- 消息时间戳 -->
        <span class="message-time">{{ formatTime(message.timestamp) }}</span>
      </div>

      <!-- 思考类型消息：支持折叠/展开 -->
      <div v-if="message.role === 'thinking'" class="message-content thinking-content">
        <!-- 折叠/展开切换按钮 -->
        <button
          class="thinking-toggle"
          @click="toggleCollapse(message.id)"
          :aria-expanded="!message.thinking_collapsed"
        >
          {{ message.thinking_collapsed ? '展开思考过程' : '收起思考过程' }}
          <span :class="['toggle-icon', { 'expanded': !message.thinking_collapsed }]">&#9660;</span>
        </button>
        <!-- 思考内容（可折叠） -->
        <div v-show="!message.thinking_collapsed" class="thinking-text">
          {{ message.content }}
        </div>
      </div>

      <!-- AI 回复消息：正常展示 -->
      <div v-else-if="message.role === 'assistant'" class="message-content assistant-content">
        <p>{{ message.content }}</p>
      </div>

      <!-- 系统通知消息：高亮展示 -->
      <div v-else-if="message.role === 'system'" class="message-content system-content">
        <p>{{ message.content }}</p>
      </div>

      <!-- 用户消息：靠右展示 -->
      <div v-else class="message-content user-content">
        <p>{{ message.content }}</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 消息列表组件逻辑
 *
 * - 接收父组件传入的 messages 数组作为渲染数据源
 * - 自动滚动到最新消息（监听 messages 变化）
 * - 思考内容折叠/展开由 review store 的 toggleThinkingCollapse 方法驱动
 * - 消息角色标签和格式化时间由本地辅助函数提供
 */

import { ref, watch, nextTick, computed } from 'vue'
import type { ReviewMessage } from '@/types/review'
import { useReviewStore } from '@/stores/review'

/** 消息列表容器 DOM 引用，用于自动滚动 */
const listContainer = ref<HTMLElement | null>(null)

/** 审核流 Store 实例 */
const reviewStore = useReviewStore()

/** 从 Store 获取消息列表 */
const messages = computed(() => reviewStore.messages)

/**
 * 角色标签映射函数
 *
 * 将英文角色名转换为中文展示标签。
 *
 * @param role - 消息角色
 * @returns 中文角色标签
 */
function roleLabel(role: ReviewMessage['role']): string {
  const labels: Record<string, string> = {
    assistant: 'AI 回复',
    system: '系统通知',
    thinking: '思考过程',
    user: '用户',
  }
  return labels[role] || role
}

/**
 * 时间格式化函数
 *
 * 将 ISO 8601 时间戳转换为更友好的本地时间展示格式。
 *
 * @param timestamp - ISO 8601 时间字符串
 * @returns 格式化后的时间字符串
 */
function formatTime(timestamp: string): string {
  try {
    const date = new Date(timestamp)
    return date.toLocaleTimeString('zh-CN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return timestamp
  }
}

/**
 * 切换思考内容折叠状态
 *
 * 调用 review store 的 toggleThinkingCollapse 方法，
 * 切换指定消息的折叠/展开状态。
 *
 * @param messageId - 要切换的消息 ID
 */
function toggleCollapse(messageId: string): void {
  reviewStore.toggleThinkingCollapse(messageId)
}

/**
 * 监听消息列表变化，自动滚动到底部
 *
 * 每当消息列表新增条目时，将容器滚动到底部，
 * 确保用户始终看到最新的合同审核输出。
 */
watch(
  () => messages.value.length,
  async () => {
    await nextTick()
    if (listContainer.value) {
      listContainer.value.scrollTop = listContainer.value.scrollHeight
    }
  }
)
</script>

<style scoped>
/* 消息列表容器 */
.message-list {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  overflow-y: auto;
  height: 100%;
  scroll-behavior: smooth;
}

/* 空状态提示 */
.message-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--color-text-muted);
}

.empty-text {
  font-size: var(--font-size-lg);
  margin-bottom: var(--spacing-sm);
}

.empty-sub {
  font-size: var(--font-size-sm);
}

/* 单条消息 */
.message-item {
  padding: var(--spacing-md);
  border-radius: var(--radius-md);
  background-color: var(--color-bg-secondary);
  border: 1px solid var(--color-border);
  transition: background-color var(--transition-fast);
}

/* 消息角色标签行 */
.message-role {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-xs);
}

/* 角色徽章 */
.role-badge {
  font-size: var(--font-size-sm);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  font-weight: 500;
}

.role-assistant {
  background-color: var(--color-info);
  color: #ffffff;
}

.role-system {
  background-color: var(--color-warning);
  color: #ffffff;
}

.role-thinking {
  background-color: var(--color-text-thinking);
  color: #ffffff;
}

.role-user {
  background-color: var(--color-success);
  color: #ffffff;
}

/* 消息时间 */
.message-time {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 消息内容区域 */
.message-content {
  line-height: 1.6;
  word-break: break-word;
}

/* AI 回复样式 */
.assistant-content {
  color: var(--color-text-primary);
}

/* 系统通知样式：居中、斜体 */
.system-content {
  color: var(--color-text-secondary);
  text-align: center;
  font-style: italic;
}

/* 思考过程样式：偏蓝紫色、等宽字体 */
.thinking-content {
  color: var(--color-text-thinking);
  font-family: var(--font-family-mono);
}

/* 用户消息样式：靠右对齐 */
.message-user {
  background-color: var(--color-bg-tertiary);
  align-self: flex-end;
  max-width: 80%;
}

.user-content {
  color: var(--color-text-primary);
  text-align: right;
}

/* 折叠切换按钮 */
.thinking-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: var(--font-size-sm);
  background: transparent;
  border: none;
  color: var(--color-text-thinking);
  padding: 4px 0;
  cursor: pointer;
}

.thinking-toggle:hover {
  color: var(--color-info);
}

/* 切换图标动画 */
.toggle-icon {
  font-size: 10px;
  transition: transform var(--transition-fast);
}

.toggle-icon.expanded {
  transform: rotate(180deg);
}

/* 思考文本内容 */
.thinking-text {
  white-space: pre-wrap;
  font-size: var(--font-size-sm);
  max-height: 200px;
  overflow-y: auto;
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  margin-top: var(--spacing-xs);
}
</style>
