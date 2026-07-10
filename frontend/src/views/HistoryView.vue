<!--
  @fileoverview 合同审核历史页面
  @description 智能合同审核系统的审核历史记录页面，
    展示用户过往的合同审核记录列表，支持分页、状态过滤、风险等级与合同类型筛选，
    点击记录可查看详细审核结果。包含顶部导航栏与审核列表表格。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 历史页面容器 -->
  <div class="history-page">
    <!-- 顶部导航栏 -->
    <nav class="history-nav">
      <!-- 页面标题 -->
      <h2 class="nav-title">审核历史</h2>
      <!-- 操作按钮 -->
      <div class="nav-actions">
        <!-- 返回审核主页按钮 -->
        <button class="nav-btn" @click="goToReview">
          &#8592; 返回审核
        </button>
      </div>
    </nav>

    <!-- 筛选条件区域 -->
    <div class="filter-bar">
      <!-- 状态过滤 -->
      <div class="filter-group">
        <label class="filter-label">状态</label>
        <select v-model="filters.status" class="filter-select" @change="loadHistory">
          <option value="">全部</option>
          <option value="completed">已完成</option>
          <option value="interrupted">已中断</option>
          <option value="failed">失败</option>
        </select>
      </div>

      <!-- 风险等级过滤 -->
      <div class="filter-group">
        <label class="filter-label">风险等级</label>
        <select v-model="filters.risk_level" class="filter-select" @change="loadHistory">
          <option value="">全部</option>
          <option value="low">低风险</option>
          <option value="medium">中风险</option>
          <option value="high">高风险</option>
          <option value="critical">严重风险</option>
        </select>
      </div>

      <!-- 合同类型过滤 -->
      <div class="filter-group">
        <label class="filter-label">合同类型</label>
        <select v-model="filters.contract_type" class="filter-select" @change="loadHistory">
          <option value="">全部</option>
          <option value="purchase">采购合同</option>
          <option value="sales">销售合同</option>
          <option value="service">劳务合同</option>
          <option value="lease">租赁合同</option>
          <option value="cooperation">合作协议</option>
          <option value="technical">技术合同</option>
          <option value="loan">借款合同</option>
        </select>
      </div>

      <!-- 时间范围过滤 -->
      <div class="filter-group">
        <label class="filter-label">时间范围</label>
        <div class="date-range">
          <input
            v-model="filters.start_date"
            type="date"
            class="filter-date"
          />
          <span class="date-separator">至</span>
          <input
            v-model="filters.end_date"
            type="date"
            class="filter-date"
          />
        </div>
      </div>

      <!-- 刷新按钮 -->
      <button class="btn-primary refresh-btn" @click="loadHistory">
        刷新
      </button>
    </div>

    <!-- 审核历史列表表格 -->
    <div class="history-table-container">
      <table v-if="historyList.length > 0" class="history-table">
        <!-- 表头 -->
        <thead>
          <tr class="table-header-row">
            <th class="table-header">会话 ID</th>
            <th class="table-header">审核时间</th>
            <th class="table-header">模式</th>
            <th class="table-header">状态</th>
            <th class="table-header">风险等级</th>
            <th class="table-header">风险评分</th>
            <th class="table-header">结论</th>
            <th class="table-header">操作</th>
          </tr>
        </thead>
        <!-- 表体 -->
        <tbody>
          <tr v-for="item in historyList" :key="item.thread_id" class="table-row">
            <!-- 会话 ID（等宽字体展示） -->
            <td class="table-cell text-mono">{{ item.thread_id }}</td>
            <!-- 审核时间 -->
            <td class="table-cell">{{ formatDate(item.updated_at) }}</td>
            <!-- 审核模式 -->
            <td class="table-cell">{{ item.mode === 'strict' ? '严格' : '标准' }}</td>
            <!-- 状态标签 -->
            <td class="table-cell">
              <span :class="['status-badge', `status-${item.status}`]">
                {{ statusLabel(item.status) }}
              </span>
            </td>
            <!-- 风险等级标签 -->
            <td class="table-cell">
              <span :class="['risk-badge', `risk-${item.risk_level}`]">
                {{ riskLabel(item.risk_level) }}
              </span>
            </td>
            <!-- 风险评分数字 -->
            <td class="table-cell text-mono">{{ item.risk_score }}</td>
            <!-- 结论 -->
            <td class="table-cell">{{ conclusionLabel(item.conclusion) }}</td>
            <!-- 操作按钮 -->
            <td class="table-cell">
              <!-- 查看详情按钮 -->
              <button class="action-btn" @click="viewDetail(item.thread_id)">
                详情
              </button>
              <!-- 中断状态记录可恢复 -->
              <button
                v-if="item.status === 'interrupted'"
                class="action-btn action-resume"
                @click="resumeFromHistory(item.thread_id)"
              >
                恢复
              </button>
              <!-- 删除按钮 -->
              <button class="action-btn action-delete" @click="deleteRecord(item.thread_id)">
                删除
              </button>
            </td>
          </tr>
        </tbody>
      </table>

      <!-- 空状态提示 -->
      <div v-else class="history-empty">
        <p class="empty-text">暂无合同审核历史记录</p>
        <button class="btn-primary" @click="goToReview">开始审核</button>
      </div>
    </div>

    <!-- 分页控件 -->
    <div v-if="totalPages > 1" class="pagination">
      <!-- 上一页按钮 -->
      <button
        class="page-btn"
        :disabled="currentPage <= 1"
        @click="goToPage(currentPage - 1)"
      >
        上一页
      </button>
      <!-- 页码展示 -->
      <span class="page-info">
        {{ currentPage }} / {{ totalPages }}（共 {{ totalRecords }} 条记录）
      </span>
      <!-- 下一页按钮 -->
      <button
        class="page-btn"
        :disabled="currentPage >= totalPages"
        @click="goToPage(currentPage + 1)"
      >
        下一页
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 合同审核历史页面逻辑
 *
 * - 使用 historyService API 获取审核历史列表
 * - 支持状态/风险等级/合同类型/时间范围四种筛选维度
 * - 分页展示历史记录
 * - 支持查看详情、恢复中断审核、删除记录操作
 */

import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { historyService, type HistoryListParams, type HistoryListResponse } from '@/services/api'
import type { ReviewSession } from '@/types/review'

/** Vue Router 实例 */
const router = useRouter()

/** 审核历史列表数据 */
const historyList = ref<ReviewSession[]>([])

/** 当前页码 */
const currentPage = ref<number>(1)

/** 每页数量 */
const pageSize = ref<number>(10)

/** 总记录数 */
const totalRecords = ref<number>(0)

/** 总页数 */
const totalPages = ref<number>(1)

/** 加载状态 */
const loading = ref<boolean>(false)

/** 筛选条件 */
const filters = ref<HistoryListParams>({
  status: '',
  risk_level: '',
  contract_type: '',
  start_date: '',
  end_date: '',
})

/**
 * 页面加载时获取历史数据
 */
onMounted(() => {
  loadHistory()
})

/**
 * 加载审核历史数据
 *
 * 调用 historyService API 获取筛选后的历史列表。
 */
async function loadHistory(): Promise<void> {
  loading.value = true
  try {
    const params: HistoryListParams = {
      page: currentPage.value,
      pageSize: pageSize.value,
      ...filters.value,
    }
    const response: HistoryListResponse = await historyService.getList(params)
    historyList.value = response.items
    totalRecords.value = response.total
    totalPages.value = Math.ceil(response.total / pageSize.value)
  } catch (err: any) {
    console.error('加载审核历史失败:', err.message)
  } finally {
    loading.value = false
  }
}

/**
 * 分页跳转
 *
 * @param page - 目标页码
 */
function goToPage(page: number): void {
  currentPage.value = page
  loadHistory()
}

/**
 * 跳转至审核主页
 */
function goToReview(): void {
  router.push('/review')
}

/**
 * 查看审核详情
 *
 * 跳转至审核主页并加载指定会话的详情数据。
 *
 * @param threadId - 审核会话标识
 */
function viewDetail(threadId: string): void {
  router.push({ path: '/review', query: { thread_id: threadId } })
}

/**
 * 从历史记录恢复中断的审核
 *
 * @param threadId - 审核会话标识
 */
function resumeFromHistory(threadId: string): void {
  router.push({ path: '/review', query: { thread_id: threadId, action: 'resume' } })
}

/**
 * 删除审核历史记录
 *
 * @param threadId - 要删除的会话标识
 */
async function deleteRecord(threadId: string): Promise<void> {
  try {
    await historyService.deleteRecord(threadId)
    /** 删除成功后重新加载列表 */
    loadHistory()
  } catch (err: any) {
    console.error('删除审核记录失败:', err.message)
  }
}

/**
 * 状态中文标签映射
 */
function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: '等待',
    running: '进行中',
    interrupted: '已中断',
    completed: '已完成',
    failed: '失败',
  }
  return labels[status] || status
}

/**
 * 风险等级中文标签映射
 */
function riskLabel(level: string): string {
  const labels: Record<string, string> = {
    low: '低',
    medium: '中',
    high: '高',
    critical: '严重',
  }
  return labels[level] || level
}

/**
 * 结论中文标签映射
 */
function conclusionLabel(conclusion?: string): string {
  if (!conclusion) return '-'
  const labels: Record<string, string> = {
    approved: '通过',
    rejected: '拒绝',
    needs_review: '需复审',
  }
  return labels[conclusion] || conclusion
}

/**
 * 日期格式化函数
 *
 * @param dateStr - ISO 8601 日期字符串
 * @returns 格式化后的日期时间字符串
 */
function formatDate(dateStr: string): string {
  try {
    return new Date(dateStr).toLocaleString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return dateStr
  }
}
</script>

<style scoped>
/* 历史页面 */
.history-page {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
  height: 100vh;
  padding: var(--spacing-md);
  background-color: var(--color-bg-primary);
}

/* 顶部导航栏 */
.history-nav {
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

.nav-btn {
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-primary);
}

/* 筛选条件区域 */
.filter-bar {
  display: flex;
  align-items: center;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-lg);
}

.filter-group {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.filter-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.filter-select,
.filter-date {
  padding: var(--spacing-xs) var(--spacing-sm);
  font-size: var(--font-size-sm);
  min-width: 100px;
}

.date-range {
  display: flex;
  align-items: center;
  gap: var(--spacing-xs);
}

.date-separator {
  color: var(--color-text-muted);
  font-size: var(--font-size-sm);
}

.refresh-btn {
  padding: var(--spacing-xs) var(--spacing-md);
  font-size: var(--font-size-sm);
}

/* 历史表格容器 */
.history-table-container {
  flex: 1;
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-lg);
  overflow-x: auto;
  padding: var(--spacing-md);
}

/* 历史表格 */
.history-table {
  width: 100%;
  border-collapse: collapse;
}

.table-header-row {
  border-bottom: 2px solid var(--color-border-hover);
}

.table-header {
  padding: var(--spacing-sm);
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  text-align: left;
  font-weight: 500;
}

.table-row {
  border-bottom: 1px solid var(--color-border);
}

.table-row:hover {
  background-color: var(--color-bg-hover);
}

.table-cell {
  padding: var(--spacing-sm);
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
}

/* 状态徽章 */
.status-badge {
  font-size: var(--font-size-sm);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
}

.status-completed { background-color: rgba(46, 204, 113, 0.2); color: var(--color-success); }
.status-interrupted { background-color: rgba(243, 156, 18, 0.2); color: var(--color-warning); }
.status-failed { background-color: rgba(231, 76, 60, 0.2); color: var(--color-error); }
.status-running { background-color: rgba(93, 173, 226, 0.2); color: var(--color-info); }

/* 风险徽章 */
.risk-badge {
  font-size: var(--font-size-sm);
  padding: 2px 8px;
  border-radius: var(--radius-sm);
}

.risk-low { color: var(--color-risk-low); }
.risk-medium { color: var(--color-risk-medium); }
.risk-high { color: var(--color-risk-high); }
.risk-critical { color: var(--color-risk-critical); }

/* 操作按钮 */
.action-btn {
  padding: 2px 8px;
  font-size: var(--font-size-sm);
  background-color: var(--color-bg-tertiary);
  color: var(--color-text-primary);
}

.action-resume {
  color: var(--color-info);
  border-color: var(--color-info);
}

.action-delete {
  color: var(--color-error);
  border-color: var(--color-error);
}

/* 空状态 */
.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--spacing-xl);
  color: var(--color-text-muted);
}

.empty-text {
  font-size: var(--font-size-lg);
  margin-bottom: var(--spacing-md);
}

/* 分页 */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
}

.page-btn {
  padding: var(--spacing-xs) var(--spacing-md);
  font-size: var(--font-size-sm);
}

.page-btn:disabled {
  opacity: 0.5;
}

.page-info {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}
</style>
