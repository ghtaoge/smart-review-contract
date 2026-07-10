<!--
  @fileoverview 风险条款与合规评分面板组件
  @description 合同审核对话界面右侧面板中的风险展示组件，
    显示风险等级标签、风险评分数字、法律合规评分、风险条款列表、合规性标记
    以及 AI 生成的审核意见摘要，帮助用户快速评估合同法律合规风险。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 风险面板容器 -->
  <div class="risk-panel card">
    <!-- 面板标题 -->
    <h3 class="panel-title">风险与合规评估</h3>

    <!-- 风险等级与评分展示 -->
    <div class="risk-score-section">
      <!-- 风险评分数字（大号展示） -->
      <div class="risk-score-display">
        <span :class="['risk-score-number', `risk-${riskLevel}`]">{{ riskScore }}</span>
        <span class="risk-score-unit">/ 100</span>
      </div>
      <!-- 风险等级标签 -->
      <div :class="['risk-level-badge', `risk-${riskLevel}`]">
        {{ riskLevelLabel }}
      </div>
    </div>

    <!-- 法律合规评分展示 -->
    <div class="compliance-score-section">
      <div class="section-label">法律合规评分</div>
      <div class="compliance-score-bar-container">
        <div
          class="compliance-score-bar-fill"
          :style="{ width: `${legalComplianceScore}%` }"
        ></div>
      </div>
      <div class="compliance-score-number">
        <span :class="['score-value', getComplianceScoreClass()]">{{ legalComplianceScore }}</span>
        <span class="score-unit">/ 100</span>
      </div>
    </div>

    <!-- 风险条款列表 -->
    <div class="risk-clauses-section" v-if="riskClauses.length > 0">
      <div class="section-label">风险条款（{{ riskClauses.length }}项）</div>
      <ul class="risk-clauses-list">
        <!-- 遍历风险条款，按严重程度标记颜色 -->
        <li
          v-for="(clause, index) in riskClauses"
          :key="index"
          :class="['risk-clause-item', `severity-${clause.severity}`]"
        >
          <!-- 风险类型标签 -->
          <span :class="['risk-type-badge', `type-${clause.risk_type}`]">
            {{ riskTypeLabel(clause.risk_type) }}
          </span>
          <!-- 严重程度标签 -->
          <span :class="['severity-badge', `severity-${clause.severity}`]">
            {{ severityLabel(clause.severity) }}
          </span>
          <!-- 风险描述 -->
          <span class="clause-description">{{ clause.description }}</span>
        </li>
      </ul>
    </div>

    <!-- 合规性标记列表 -->
    <div class="compliance-section" v-if="complianceTags.length > 0">
      <div class="section-label">合规检查</div>
      <ul class="compliance-list">
        <!-- 遍历合规维度，标记通过/未通过 -->
        <li
          v-for="tag in complianceTags"
          :key="tag.dimension"
          :class="['compliance-item', tag.passed ? 'passed' : 'failed']"
        >
          <!-- 通过/未通过图标 -->
          <span :class="['compliance-icon', tag.passed ? 'icon-pass' : 'icon-fail']">
            {{ tag.passed ? '&#10003;' : '&#10007;' }}
          </span>
          <!-- 合规维度名称 -->
          <span class="compliance-dimension">{{ tag.dimension }}</span>
          <!-- 未通过时展示原因 -->
          <span v-if="!tag.passed && tag.reason" class="compliance-reason">
            {{ tag.reason }}
          </span>
        </li>
      </ul>
    </div>

    <!-- 审核意见摘要 -->
    <div class="summary-section" v-if="summary">
      <div class="section-label">审核意见</div>
      <p class="summary-text">{{ summary }}</p>
    </div>

    <!-- 无风险数据时的空状态 -->
    <div v-if="riskScore === 0 && !summary" class="risk-empty">
      <p>等待风险评估结果...</p>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 风险条款与合规评分面板组件逻辑
 *
 * - 从 review store 获取风险等级、评分、法律合规评分、风险条款和合规标记
 * - 风险等级标签根据 level 映射为中文展示文本
 * - 法律合规评分使用进度条和数字双重展示
 * - 风险条款按类型和严重程度分类展示
 * - 合规标记列表动态渲染通过/未通过维度
 */

import { computed } from 'vue'
import { useReviewStore } from '@/stores/review'
import type { ComplianceTag } from '@/types/review'
import type { RiskClauseDetail } from '@/types/contract'

/** 审核流 Store 实例 */
const reviewStore = useReviewStore()

/** 当前风险等级 */
const riskLevel = computed(() => reviewStore.riskLevel)

/** 当前风险评分（0-100） */
const riskScore = computed(() => reviewStore.riskScore)

/** 法律合规评分（0-100） */
const legalComplianceScore = computed(() => reviewStore.legalComplianceScore)

/** 风险条款列表 */
const riskClauses = computed<RiskClauseDetail[]>(() => reviewStore.riskClauses)

/** 合规性检查标记列表（从中断载荷或消息中提取） */
const complianceTags = computed<ComplianceTag[]>(() => {
  /** 优先从中断载荷中获取合规标记 */
  if (reviewStore.interruptPayload?.risk_info?.compliance_tags) {
    return reviewStore.interruptPayload.risk_info.compliance_tags
  }
  /** 其次从最近一条含风险信息的消息中提取 */
  for (let i = reviewStore.messages.length - 1; i >= 0; i--) {
    const msg = reviewStore.messages[i]
    if (msg.risk_info?.compliance_tags) {
      return msg.risk_info.compliance_tags
    }
  }
  /** 最后从要素检查结果中提取 */
  if (reviewStore.essentialCheckResult) {
    return reviewStore.essentialCheckResult.items.map(item => ({
      dimension: item.name,
      passed: item.passed,
      reason: item.reason,
    }))
  }
  return []
})

/** AI 生成的审核意见摘要 */
const summary = computed<string>(() => {
  /** 从最近一条含风险信息的消息中提取 */
  for (let i = reviewStore.messages.length - 1; i >= 0; i--) {
    const msg = reviewStore.messages[i]
    if (msg.risk_info?.summary) {
      return msg.risk_info.summary
    }
  }
  return ''
})

/**
 * 风险等级中文标签映射
 */
const riskLevelLabel = computed(() => {
  const labels: Record<string, string> = {
    low: '低风险',
    medium: '中风险',
    high: '高风险',
    critical: '严重风险',
  }
  return labels[riskLevel.value] || '未知'
})

/**
 * 风险类型中文标签映射
 */
function riskTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    legal: '法律违规',
    ambiguous: '表述模糊',
    unbalanced: '权利不对等',
    missing: '条款缺失',
    penalty: '违约不明',
  }
  return labels[type] || type
}

/**
 * 严重程度中文标签映射
 */
function severityLabel(severity: string): string {
  const labels: Record<string, string> = {
    low: '轻微',
    medium: '中等',
    high: '严重',
    critical: '致命',
  }
  return labels[severity] || severity
}

/**
 * 合规评分颜色类名
 */
function getComplianceScoreClass(): string {
  if (legalComplianceScore.value >= 80) return 'score-good'
  if (legalComplianceScore.value >= 60) return 'score-medium'
  if (legalComplianceScore.value >= 40) return 'score-poor'
  return 'score-critical'
}
</script>

<style scoped>
/* 风险面板 */
.risk-panel {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 面板标题 */
.panel-title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

/* 风险评分展示区域 */
.risk-score-section {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--spacing-md);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-md);
}

/* 风险评分数字 */
.risk-score-display {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.risk-score-number {
  font-size: 48px;
  font-weight: 700;
  line-height: 1;
}

.risk-score-unit {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 风险等级标签 */
.risk-level-badge {
  font-size: var(--font-size-base);
  font-weight: 600;
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-md);
  text-align: center;
}

/* 风险等级对应的颜色 */
.risk-low { color: var(--color-risk-low); }
.risk-low.risk-level-badge { background-color: rgba(46, 204, 113, 0.2); border: 1px solid var(--color-risk-low); }
.risk-medium { color: var(--color-risk-medium); }
.risk-medium.risk-level-badge { background-color: rgba(243, 156, 18, 0.2); border: 1px solid var(--color-risk-medium); }
.risk-high { color: var(--color-risk-high); }
.risk-high.risk-level-badge { background-color: rgba(231, 76, 60, 0.2); border: 1px solid var(--color-risk-high); }
.risk-critical { color: var(--color-risk-critical); }
.risk-critical.risk-level-badge { background-color: rgba(192, 57, 43, 0.3); border: 1px solid var(--color-risk-critical); }

/* 法律合规评分区域 */
.compliance-score-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.compliance-score-bar-container {
  width: 100%;
  height: 6px;
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
  overflow: hidden;
}

.compliance-score-bar-fill {
  height: 100%;
  background-color: var(--color-success);
  border-radius: var(--radius-sm);
  transition: width var(--transition-normal);
}

.compliance-score-number {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.score-value {
  font-size: var(--font-size-xl);
  font-weight: 700;
}

.score-good { color: var(--color-success); }
.score-medium { color: var(--color-warning); }
.score-poor { color: var(--color-error); }
.score-critical { color: var(--color-risk-critical); }

.score-unit {
  font-size: var(--font-size-sm);
  color: var(--color-text-muted);
}

/* 风险条款区域 */
.risk-clauses-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.risk-clauses-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.risk-clause-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
}

.severity-low { background-color: rgba(46, 204, 113, 0.1); }
.severity-medium { background-color: rgba(243, 156, 18, 0.1); }
.severity-high { background-color: rgba(231, 76, 60, 0.1); }
.severity-critical { background-color: rgba(192, 57, 43, 0.2); }

/* 风险类型徽章 */
.risk-type-badge {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  font-weight: 500;
}

.type-legal { background-color: rgba(231, 76, 60, 0.2); color: var(--color-error); }
.type-ambiguous { background-color: rgba(243, 156, 18, 0.2); color: var(--color-warning); }
.type-unbalanced { background-color: rgba(155, 89, 182, 0.2); color: #9b59b6; }
.type-missing { background-color: rgba(93, 173, 226, 0.2); color: var(--color-info); }
.type-penalty { background-color: rgba(192, 57, 43, 0.2); color: var(--color-risk-critical); }

/* 严重程度徽章 */
.severity-badge {
  font-size: 11px;
  padding: 2px 6px;
  border-radius: var(--radius-sm);
  font-weight: 500;
}

.severity-badge.severity-low { color: var(--color-success); }
.severity-badge.severity-medium { color: var(--color-warning); }
.severity-badge.severity-high { color: var(--color-error); }
.severity-badge.severity-critical { color: var(--color-risk-critical); }

.clause-description {
  flex: 1;
  color: var(--color-text-primary);
}

/* 合规检查区域 */
.compliance-section {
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

/* 合规列表 */
.compliance-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

/* 合规检查条目 */
.compliance-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
}

.compliance-item.passed { color: var(--color-success); }
.compliance-item.failed { color: var(--color-error); background-color: rgba(231, 76, 60, 0.1); }

/* 通过/未通过图标 */
.compliance-icon {
  font-size: 14px;
  width: 20px;
  text-align: center;
}

.icon-pass { color: var(--color-success); }
.icon-fail { color: var(--color-error); }

/* 合规维度名称 */
.compliance-dimension { flex: 1; }

/* 未通过原因 */
.compliance-reason {
  font-size: var(--font-size-sm);
  color: var(--color-error);
  opacity: 0.8;
}

/* 审核意见区域 */
.summary-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.summary-text {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  line-height: 1.6;
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-sm);
}

/* 空状态提示 */
.risk-empty {
  text-align: center;
  color: var(--color-text-muted);
  padding: var(--spacing-lg);
}
</style>
