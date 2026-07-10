/**
 * @fileoverview 合同数据类型定义
 * @description 智能合同审核系统中合同 OCR 识别与结构化提取的数据类型定义，
 *   包含合同基本信息、合同类型枚举、要素检查结果、风险条款详情等。
 *   用于展示合同信息卡片组件及 AI 审核节点的输入数据。
 * @author smart-review-contract 开源社区
 * @license MIT
 */

/**
 * 合同类型枚举
 *
 * 支持的合同分类类型，用于 OCR 识别后的合同归类。
 */
export enum ContractType {
  /** 采购合同 - 企业采购商品或服务 */
  PURCHASE = 'purchase',
  /** 销售合同 - 企业销售商品或服务 */
  SALES = 'sales',
  /** 劳务合同 - 劳务派遣或外包服务 */
  SERVICE = 'service',
  /** 租赁合同 - 房屋/设备租赁 */
  LEASE = 'lease',
  /** 合作协议 - 合作开发/联合经营 */
  COOPERATION = 'cooperation',
  /** 技术合同 - 技术开发/转让/咨询 */
  TECHNICAL = 'technical',
  /** 借款合同 - 借贷/融资 */
  LOAN = 'loan',
  /** 其他类型 */
  OTHER = 'other',
}

/**
 * 合同数据结构
 *
 * OCR 识别引擎从合同文件中提取的完整结构化数据，
 * 涵盖合同编号、类型、甲乙方信息、金额、期限、盖章状态等。
 */
export interface ContractData {
  /** 合同编号（如 HT-2024-001） */
  contract_number: string
  /** 合同类型 */
  contract_type: ContractType | string
  /** 合同标题/名称 */
  contract_title: string
  /** 甲方信息（通常为签约主导方） */
  party_a: ContractParty
  /** 乙方信息（通常为签约合作方） */
  party_b: ContractParty
  /** 合同总金额（元），无金额合同为 0 */
  contract_amount: number
  /** 合同金额类型：fixed（固定金额）、variable（可变金额）、none（无金额） */
  amount_type: 'fixed' | 'variable' | 'none'
  /** 合同签订日期（ISO 8601 格式） */
  sign_date: string
  /** 合同生效日期 */
  effective_date: string
  /** 合同终止日期 */
  expiry_date: string
  /** 合同期限描述（如"一年"、"自签订之日起至项目完工"） */
  contract_period: string
  /** 合同条款列表 */
  clauses: ClauseData[]
  /** 要素检查结果 */
  essential_check_result: EssentialCheckResult
  /** 盖章状态：both（双方盖章）、party_a_only（仅甲方盖章）、party_b_only（仅乙方盖章）、none（未盖章）、unknown（无法识别） */
  seal_status: 'both' | 'party_a_only' | 'party_b_only' | 'none' | 'unknown'
  /** 合同备注/附注 */
  remarks?: string
  /** OCR 识别置信度（0-1），低于阈值时建议人工复核 */
  ocr_confidence: number
}

/**
 * 合同交易方信息
 *
 * 合同上甲方或乙方的基本企业/个人信息，
 * 包含名称、法定代表人、联系方式、地址等。
 */
export interface ContractParty {
  /** 甲方/乙方名称 */
  name: string
  /** 统一社会信用代码/身份证号 */
  identity_number: string
  /** 法定代表人/负责人 */
  legal_representative?: string
  /** 联系地址 */
  address?: string
  /** 联系电话 */
  phone?: string
  /** 联系邮箱 */
  email?: string
  /** 开户银行 */
  bank_name?: string
  /** 银行账号 */
  bank_account?: string
}

/**
 * 合同条款数据
 *
 * OCR 提取的单个合同条款信息，
 * 包含条款序号、标题、正文内容及风险标记。
 */
export interface ClauseData {
  /** 条款序号（如"第一条"、"3.1"） */
  clause_number: string
  /** 条款标题 */
  clause_title: string
  /** 条款正文内容 */
  clause_content: string
  /** 是否为风险条款 */
  is_risk_clause: boolean
  /** 风险条款详情（仅当 is_risk_clause 为 true 时有值） */
  risk_detail?: RiskClauseDetail
}

/**
 * 要素检查结果
 *
 * 合同必备要素的完整性检查结果，
 * 检查合同是否包含法律要求的必要条款和信息。
 */
export interface EssentialCheckResult {
  /** 检查项列表 */
  items: EssentialCheckItem[]
  /** 通过的检查项数量 */
  passed_count: number
  /** 总检查项数量 */
  total_count: number
  /** 要素完整性评分（0-100） */
  completeness_score: number
}

/**
 * 单个要素检查项
 *
 * 合同必备要素的单项检查结果。
 */
export interface EssentialCheckItem {
  /** 检查项名称（如"合同编号"、"甲方信息"、"签约日期"等） */
  name: string
  /** 是否通过检查（该项要素是否存在且格式正确） */
  passed: boolean
  /** 未通过时的具体原因说明 */
  reason?: string
  /** 重要程度：required（法律必备）、recommended（强烈建议）、optional（可选） */
  importance: 'required' | 'recommended' | 'optional'
}

/**
 * 风险条款详情
 *
 * AI 识别的风险条款的详细分析结果，
 * 包含风险类型、严重程度、法律依据和修改建议。
 */
export interface RiskClauseDetail {
  /** 风险类型：legal（法律违规）、ambiguous（表述模糊）、unbalanced（权利义务不对等）、missing（关键条款缺失）、 penalty（违约责任不明） */
  risk_type: 'legal' | 'ambiguous' | 'unbalanced' | 'missing' | 'penalty'
  /** 风险严重程度：low（轻微）、medium（中等）、high（严重）、critical（致命） */
  severity: 'low' | 'medium' | 'high' | 'critical'
  /** 风险描述说明 */
  description: string
  /** 法律依据/参考法规（如《合同法》第 XX 条） */
  legal_basis?: string
  /** AI 生成的条款修改建议 */
  suggested_revision?: string
  /** 对甲方的影响评估 */
  impact_to_party_a?: string
  /** 对乙方的影响评估 */
  impact_to_party_b?: string
}
