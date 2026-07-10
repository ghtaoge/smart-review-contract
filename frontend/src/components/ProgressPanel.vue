<!--
  @fileoverview 合同审核节点执行进度面板组件
  @description 审核对话界面右侧面板中的进度展示组件，
    显示当前节点名称、进度条、已完成节点列表与节点执行序列，
    合同审核流程节点：OCR识别 → 条款提取 → 要素检查 → 风险条款检测 → 法律合规 → 风险评估 → 审批
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 进度面板容器 -->
  <div class="progress-panel card">
    <!-- 面板标题 -->
    <div class="panel-header">
      <h3 class="panel-title">审核进度</h3>
      <!-- 进度百分比数字展示 -->
      <span class="progress-percentage">{{ progress }}%</span>
    </div>

    <!-- 进度条 -->
    <div class="progress-bar-container">
      <div
        class="progress-bar-fill"
        :style="{ width: `${progress}%` }"
        role="progressbar"
        :aria-valuenow="progress"
        aria-valuemin="0"
        aria-valuemax="100"
      ></div>
    </div>

    <!-- 当前节点信息 -->
    <div class="current-node-section" v-if="currentNode">
      <div class="section-label">当前节点</div>
      <div class="current-node-name">
        <span class="node-indicator running"></span>
        {{ currentNode }}
      </div>
    </div>

    <!-- 空闲状态提示 -->
    <div v-else class="idle-hint">
      <p>等待合同审核开始</p>
    </div>

    <!-- 节点执行序列 -->
    <div class="node-sequence-section" v-if="nodeSequence.length > 0">
      <div class="section-label">合同审核流程</div>
      <ul class="node-sequence-list">
        <!-- 遍历节点序列，标记已完成/正在执行/待执行 -->
        <li
          v-for="(node, index) in nodeSequence"
          :key="index"
          :class="['node-sequence-item', getNodeStatusClass(node)]"
        >
          <span :class="['node-indicator', getNodeStatusClass(node)]"></span>
          <span class="node-name">{{ node }}</span>
          <!-- 已完成标记 -->
          <span v-if="isNodeCompleted(node)" class="node-check">&#10003;</span>
        </li>
      </ul>
    </div>

    <!-- 已完成节点数量统计 -->
    <div class="completed-stats" v-if="completedNodes.length > 0">
      已完成 {{ completedNodes.length }} / {{ nodeSequence.length || completedNodes.length }} 个节点
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 进度面板组件逻辑
 *
 * - 从 review store 获取进度、当前节点、节点序列和已完成节点
 * - 合同审核节点序列为固定的7个步骤
 * - 根据节点状态动态计算样式类名（完成/运行/待执行）
 * - 进度条宽度与 progress 百分比同步更新
 */

import { computed } from 'vue'
import { useReviewStore } from '@/stores/review'

/** 审核流 Store 实例 */
const reviewStore = useReviewStore()

/** 流程执行进度百分比（0-100） */
const progress = computed(() => reviewStore.progress)

/** 当前正在执行的审核节点名称 */
const currentNode = computed(() => reviewStore.currentNode)

/** 合同审核节点执行序列 */
const nodeSequence = computed(() => reviewStore.nodeSequence)

/** 已完成的审核节点列表 */
const completedNodes = computed(() => reviewStore.completedNodes)

/**
 * 判断节点是否已完成
 *
 * @param nodeName - 节点名称
 * @returns 是否在已完成列表中
 */
function isNodeCompleted(nodeName: string): boolean {
  return completedNodes.value.includes(nodeName)
}

/**
 * 获取节点状态样式类名
 *
 * - completed：节点已完成（绿色指示器）
 * - running：节点正在执行（蓝色脉冲指示器）
 * - pending：节点待执行（灰色指示器）
 *
 * @param nodeName - 节点名称
 * @returns 状态样式类名
 */
function getNodeStatusClass(nodeName: string): string {
  if (isNodeCompleted(nodeName)) {
    return 'completed'
  }
  if (nodeName === currentNode.value) {
    return 'running'
  }
  return 'pending'
}
</script>

<style scoped>
/* 进度面板 */
.progress-panel {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 面板标题行 */
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.panel-title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

/* 进度百分比数字 */
.progress-percentage {
  font-size: var(--font-size-xl);
  font-weight: 700;
  color: var(--color-info);
}

/* 进度条容器 */
.progress-bar-container {
  width: 100%;
  height: 8px;
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  overflow: hidden;
}

/* 进度条填充 */
.progress-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--color-info), var(--color-success));
  border-radius: var(--radius-sm);
  transition: width var(--transition-normal);
}

/* 当前节点区域 */
.current-node-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

/* 分区标签 */
.section-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
}

/* 当前节点名称 */
.current-node-name {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  font-weight: 600;
}

/* 空闲提示 */
.idle-hint {
  text-align: center;
  color: var(--color-text-muted);
  padding: var(--spacing-lg);
}

/* 节点指示器（通用） */
.node-indicator {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* 已完成指示器 */
.node-indicator.completed {
  background-color: var(--color-success);
}

/* 正在执行指示器（带脉冲动画） */
.node-indicator.running {
  background-color: var(--color-info);
  animation: pulse 1.5s ease-in-out infinite;
}

/* 待执行指示器 */
.node-indicator.pending {
  background-color: var(--color-text-muted);
}

/* 脉冲动画 */
@keyframes pulse {
  0%, 100% {
    opacity: 1;
    transform: scale(1);
  }
  50% {
    opacity: 0.6;
    transform: scale(1.3);
  }
}

/* 节点序列区域 */
.node-sequence-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

/* 节点序列列表 */
.node-sequence-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

/* 单个节点序列条目 */
.node-sequence-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
}

.node-sequence-item.completed {
  color: var(--color-success);
}

.node-sequence-item.running {
  color: var(--color-info);
  background-color: var(--color-bg-hover);
}

.node-sequence-item.pending {
  color: var(--color-text-muted);
}

/* 节点名称 */
.node-name {
  flex: 1;
}

/* 完成标记 */
.node-check {
  color: var(--color-success);
  font-size: var(--font-size-sm);
}

/* 已完成统计 */
.completed-stats {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  text-align: center;
  padding-top: var(--spacing-sm);
  border-top: 1px solid var(--color-border);
}
</style>
