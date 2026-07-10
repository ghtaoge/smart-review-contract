# 贡献指南 — Contributing Guide

感谢你对智能合同审核 Agent 项目的关注！以下是贡献方式：

## 如何贡献

### 报告 Bug

1. 在 [GitHub Issues](https://github.com/your-username/smart-review-contract/issues) 创建新 Issue
2. 描述 Bug 的复现步骤、预期行为和实际行为
3. 附上相关的日志、截图或错误信息

### 提交功能建议

1. 创建 Issue，描述功能需求和使用场景
2. 说明为什么这个功能对合同审核有价值
3. 等待维护者回复确认后再开始开发

### 提交代码

1. **Fork 项目** → 创建你的分支
2. **开发** → 在分支上实现功能或修复 Bug
3. **测试** → 确保所有测试通过
4. **提交** → 使用规范的 commit message

### Commit Message 规范

```
feat: 新功能
fix: Bug 修复
docs: 文档更新
refactor: 代码重构
test: 测试相关
chore: 构建/配置相关
```

示例：
- `feat: 添加条款交叉验证节点`
- `fix: 修复合同违约金比例计算错误`
- `docs: 更新合同风险评分算法说明`
- `feat: 增加法律合规专项检查（strict 模式）`
- `fix: 修复条款提取遗漏保密条款的问题`

## 代码规范

### Python 后端

- 所有方法 `async`，方法名以 `Async` 结尾
- 使用中文 docstring 说明函数用途、参数和返回值
- Service 层禁止写 SQL 查询，必须委托 Repository
- 业务规则不符时抛异常，不要用 null 表示失败
- 文件编码 UTF-8

### Vue 3 前端

- TypeScript 严格模式
- Vue SFC 使用 `<script setup lang="ts">`
- Pinia store 管理状态
- 中文注释说明组件用途

### 隐私保护

- **不要提交 API Key、密码、公司内部信息**
- 使用 `your-api-key` 等占位符替代敏感信息
- `.env` 文件不要提交到 Git（已在 `.gitignore` 中排除）

## 测试要求

- 新功能必须有对应测试
- Bug 修复必须有验证测试
- 运行 `pytest app/tests/ -v` 确保所有测试通过

## 许可证

本项目使用 MIT License。提交的代码将自动以 MIT License 发布。

---

如有疑问，欢迎在 Issues 中提问！
