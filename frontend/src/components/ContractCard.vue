<!--
  @fileoverview 合同信息卡片组件
  @description 合同审核对话界面中的合同数据展示组件，
    以表格形式展示 OCR 识别提取的合同结构化数据，
    包括合同编号、类型、甲乙方信息、金额、期限、盖章状态等，
    替代 InvoiceCard，展示合同特有的要素信息。
  @author smart-review-contract 开源社区
  @license MIT
-->
<template>
  <!-- 合同卡片容器 -->
  <div class="contract-card card">
    <!-- 卡片标题：合同编号与类型 -->
    <div class="card-header">
      <h3 class="card-title">合同信息</h3>
      <!-- 合同类型标签 -->
      <span :class="['contract-type-badge', `type-${contract.contract_type}`]">
        {{ contractTypeLabel }}
      </span>
    </div>

    <!-- OCR 置信度警告 -->
    <div v-if="contract.ocr_confidence < 0.8" class="ocr-warning">
      <span class="warning-icon">&#9888;</span>
      OCR 识别置信度较低（{{ (contract.ocr_confidence * 100).toFixed(0) }}%），建议人工复核
    </div>

    <!-- 合同基本信息表格 -->
    <table class="contract-table">
      <tbody>
        <!-- 合同编号 -->
        <tr class="table-row">
          <td class="table-label">合同编号</td>
          <td class="table-value text-mono">{{ contract.contract_number }}</td>
        </tr>
        <!-- 合同标题 -->
        <tr class="table-row">
          <td class="table-label">合同标题</td>
          <td class="table-value">{{ contract.contract_title }}</td>
        </tr>
        <!-- 签订日期 -->
        <tr class="table-row">
          <td class="table-label">签订日期</td>
          <td class="table-value">{{ contract.sign_date }}</td>
        </tr>
        <!-- 生效日期 -->
        <tr class="table-row">
          <td class="table-label">生效日期</td>
          <td class="table-value">{{ contract.effective_date }}</td>
        </tr>
        <!-- 终止日期 -->
        <tr class="table-row">
          <td class="table-label">终止日期</td>
          <td class="table-value">{{ contract.expiry_date }}</td>
        </tr>
        <!-- 合同期限 -->
        <tr class="table-row">
          <td class="table-label">合同期限</td>
          <td class="table-value">{{ contract.contract_period }}</td>
        </tr>
      </tbody>
    </table>

    <!-- 甲方信息 -->
    <div class="party-section">
      <div class="section-label">甲方（签约主导方）</div>
      <table class="party-table">
        <tbody>
          <tr class="table-row">
            <td class="table-label">名称</td>
            <td class="table-value">{{ contract.party_a.name }}</td>
          </tr>
          <tr class="table-row">
            <td class="table-label">信用代码</td>
            <td class="table-value text-mono">{{ contract.party_a.identity_number }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_a.legal_representative">
            <td class="table-label">法定代表人</td>
            <td class="table-value">{{ contract.party_a.legal_representative }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_a.phone">
            <td class="table-label">联系电话</td>
            <td class="table-value">{{ contract.party_a.phone }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_a.bank_account">
            <td class="table-label">开户行账号</td>
            <td class="table-value">{{ contract.party_a.bank_name }} {{ contract.party_a.bank_account }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 乙方信息 -->
    <div class="party-section">
      <div class="section-label">乙方（签约合作方）</div>
      <table class="party-table">
        <tbody>
          <tr class="table-row">
            <td class="table-label">名称</td>
            <td class="table-value">{{ contract.party_b.name }}</td>
          </tr>
          <tr class="table-row">
            <td class="table-label">信用代码</td>
            <td class="table-value text-mono">{{ contract.party_b.identity_number }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_b.legal_representative">
            <td class="table-label">法定代表人</td>
            <td class="table-value">{{ contract.party_b.legal_representative }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_b.phone">
            <td class="table-label">联系电话</td>
            <td class="table-value">{{ contract.party_b.phone }}</td>
          </tr>
          <tr class="table-row" v-if="contract.party_b.bank_account">
            <td class="table-label">开户行账号</td>
            <td class="table-value">{{ contract.party_b.bank_name }} {{ contract.party_b.bank_account }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 合同金额 -->
    <div class="amount-section">
      <div class="section-label">合同金额</div>
      <div class="amount-row">
        <div class="amount-item amount-total">
          <span class="amount-label">
            {{ contract.amount_type === 'none' ? '无固定金额' : (contract.amount_type === 'variable' ? '可变金额' : '固定金额') }}
          </span>
          <span v-if="contract.amount_type !== 'none'" class="amount-value text-mono">
            {{ formatAmount(contract.contract_amount) }} 元
          </span>
          <span v-else class="amount-value text-muted">--</span>
        </div>
      </div>
    </div>

    <!-- 盖章状态 -->
    <div class="seal-section">
      <div class="section-label">盖章状态</div>
      <div :class="['seal-badge', `seal-${contract.seal_status}`]">
        {{ sealStatusLabel }}
      </div>
    </div>

    <!-- 要素完整性评分 -->
    <div class="essential-section" v-if="contract.essential_check_result">
      <div class="section-label">要素完整性 {{ contract.essential_check_result.completeness_score }}%</div>
      <ul class="essential-list">
        <li
          v-for="item in contract.essential_check_result.items"
          :key="item.name"
          :class="['essential-item', item.passed ? 'passed' : 'failed', `importance-${item.importance}`]"
        >
          <span :class="['essential-icon', item.passed ? 'icon-pass' : 'icon-fail']">
            {{ item.passed ? '&#10003;' : '&#10007;' }}
          </span>
          <span class="essential-name">{{ item.name }}</span>
          <span v-if="!item.passed && item.reason" class="essential-reason">{{ item.reason }}</span>
        </li>
      </ul>
    </div>

    <!-- 备注（如有） -->
    <div class="remarks-section" v-if="contract.remarks">
      <div class="section-label">备注</div>
      <p class="remarks-text">{{ contract.remarks }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 合同信息卡片组件逻辑
 *
 * - 接收 ContractData 类型数据作为渲染源
 * - 合同类型映射为中文标签
 * - 金额格式化为带千分位的数字字符串
 * - 盖章状态映射为中文标签
 * - 低 OCR 置信度时显示警告提示
 * - 要素完整性检查项展示通过/未通过状态
 */

import { computed } from 'vue'
import type { ContractData } from '@/types/contract'

/**
 * 组件属性定义
 *
 * contract: 必填的合同结构化数据对象
 */
const props = defineProps<{
  contract: ContractData
}>()

/**
 * 合同类型中文标签映射
 *
 * 将英文合同类型枚举映射为中文展示文本。
 */
const contractTypeLabel = computed(() => {
  const labels: Record<string, string> = {
    purchase: '采购合同',
    sales: '销售合同',
    service: '劳务合同',
    lease: '租赁合同',
    cooperation: '合作协议',
    technical: '技术合同',
    loan: '借款合同',
    other: '其他类型',
  }
  return labels[props.contract.contract_type] || props.contract.contract_type
})

/**
 * 盖章状态中文标签映射
 */
const sealStatusLabel = computed(() => {
  const labels: Record<string, string> = {
    both: '双方已盖章',
    party_a_only: '仅甲方盖章',
    party_b_only: '仅乙方盖章',
    none: '未盖章',
    unknown: '无法识别',
  }
  return labels[props.contract.seal_status] || props.contract.seal_status
})

/**
 * 金额格式化函数
 *
 * 将数字金额格式化为带千分位分隔符和两位小数的字符串。
 *
 * @param value - 金额数值
 * @returns 格式化后的金额字符串（如 "1,234,567.89"）
 */
function formatAmount(value: number): string {
  return value.toLocaleString('zh-CN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}
</script>

<style scoped>
/* 合同卡片 */
.contract-card {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-md);
}

/* 卡片标题行 */
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text-primary);
  margin: 0;
}

/* 合同类型徽章 */
.contract-type-badge {
  font-size: var(--font-size-sm);
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-md);
  font-weight: 500;
}

.type-purchase { background-color: rgba(93, 173, 226, 0.2); color: var(--color-info); border: 1px solid var(--color-info); }
.type-sales { background-color: rgba(46, 204, 113, 0.2); color: var(--color-success); border: 1px solid var(--color-success); }
.type-service { background-color: rgba(155, 89, 182, 0.2); color: #9b59b6; border: 1px solid #9b59b6; }
.type-lease { background-color: rgba(243, 156, 18, 0.2); color: var(--color-warning); border: 1px solid var(--color-warning); }
.type-cooperation { background-color: rgba(52, 152, 219, 0.2); color: #3498db; border: 1px solid #3498db; }
.type-technical { background-color: rgba(26, 188, 156, 0.2); color: #1abc9c; border: 1px solid #1abc9c; }
.type-loan { background-color: rgba(231, 76, 60, 0.2); color: var(--color-error); border: 1px solid var(--color-error); }
.type-other { background-color: rgba(160, 160, 176, 0.2); color: var(--color-text-secondary); border: 1px solid var(--color-text-secondary); }

/* OCR 置信度警告 */
.ocr-warning {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-sm);
  background-color: rgba(243, 156, 18, 0.1);
  border: 1px solid var(--color-warning);
  border-radius: var(--radius-md);
  color: var(--color-warning);
  font-size: var(--font-size-sm);
}

.warning-icon {
  font-size: 16px;
}

/* 通用表格样式 */
.contract-table,
.party-table {
  width: 100%;
  border-collapse: collapse;
}

.table-row {
  border-bottom: 1px solid var(--color-border);
}

.table-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  padding: var(--spacing-xs) var(--spacing-sm);
  width: 100px;
  white-space: nowrap;
}

.table-value {
  font-size: var(--font-size-base);
  color: var(--color-text-primary);
  padding: var(--spacing-xs) var(--spacing-sm);
}

/* 分区标签 */
.section-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  font-weight: 500;
  margin-bottom: var(--spacing-xs);
}

/* 交易方区域 */
.party-section {
  padding: var(--spacing-sm);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-md);
}

/* 合同金额区域 */
.amount-section {
  padding: var(--spacing-md);
  background-color: var(--color-bg-tertiary);
  border-radius: var(--radius-md);
}

.amount-row {
  display: flex;
  justify-content: center;
}

.amount-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--spacing-xs);
}

.amount-label {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
}

.amount-value {
  font-size: var(--font-size-xl);
  color: var(--color-info);
  font-weight: 600;
}

.text-muted {
  color: var(--color-text-muted);
  font-size: var(--font-size-base);
}

/* 盖章状态区域 */
.seal-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.seal-badge {
  font-size: var(--font-size-base);
  font-weight: 600;
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-md);
  text-align: center;
}

.seal-both { background-color: rgba(46, 204, 113, 0.2); color: var(--color-success); }
.seal-party_a_only { background-color: rgba(243, 156, 18, 0.2); color: var(--color-warning); }
.seal-party_b_only { background-color: rgba(243, 156, 18, 0.2); color: var(--color-warning); }
.seal-none { background-color: rgba(231, 76, 60, 0.2); color: var(--color-error); }
.seal-unknown { background-color: rgba(160, 160, 176, 0.2); color: var(--color-text-secondary); }

/* 要素完整性区域 */
.essential-section {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.essential-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xs);
}

.essential-item {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  padding: var(--spacing-xs) var(--spacing-sm);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-sm);
}

.essential-item.passed { color: var(--color-success); }
.essential-item.failed { color: var(--color-error); background-color: rgba(231, 76, 60, 0.1); }

.essential-icon {
  font-size: 14px;
  width: 20px;
  text-align: center;
}

.icon-pass { color: var(--color-success); }
.icon-fail { color: var(--color-error); }

.essential-name { flex: 1; }
.essential-reason { color: var(--color-error); opacity: 0.8; }

.importance-required .essential-name { font-weight: 600; }

/* 备注区域 */
.remarks-section {
  padding: var(--spacing-sm);
  background-color: var(--color-bg-secondary);
  border-radius: var(--radius-sm);
}

.remarks-text {
  font-size: var(--font-size-sm);
  color: var(--color-text-secondary);
  line-height: 1.6;
}
</style>
