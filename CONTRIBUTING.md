# 贡献指南

感谢你对 AI 陪伴机器人项目的兴趣！本文档提供了如何做出贡献的指导。

## 行为准则

所有参与者应遵守我们的行为准则，确保项目是一个包容、友好的环境。

## 如何开始

### 1. Fork 项目

点击 GitHub 上的 "Fork" 按钮创建项目的个人副本。

### 2. Clone 你的 Fork

```bash
git clone https://github.com/your-username/AI_peiban.git
cd AI_peiban
```

### 3. 创建功能分支

```bash
git checkout -b feature/your-feature-name
```

使用描述性的分支名称，例如 `feature/add-character-export` 或 `fix/websocket-reconnect`。

### 4. 进行更改

- 遵循现有的代码风格
- 编写清晰的 commit 消息
- 添加必要的测试和文档

### 5. 提交你的更改

```bash
git add .
git commit -m "描述你的更改"
git push origin feature/your-feature-name
```

### 6. 创建 Pull Request

在 GitHub 上创建 Pull Request，描述你的更改和原因。

## 代码风格

### Python

- 遵循 PEP 8 风格指南
- 使用 4 空格缩进
- 在模块、类和函数之前添加文档字符串

```python
def example_function(param: str) -> str:
    """
    函数描述
    
    Args:
        param: 参数描述
        
    Returns:
        返回值描述
    """
    return param
```

### JavaScript/React

- 使用 ESLint 检查代码
- 使用 Prettier 格式化代码
- 使用明确的变量名和函数名

```javascript
// 好的
const handleUserLogin = async (username, password) => {
  // ...
}

// 避免
const h = async (u, p) => {
  // ...
}
```

## Commit 消息格式

使用简洁、有意义的 commit 消息：

```
<type>(<scope>): <subject>

<body>

<footer>
```

### 类型

- **feat**: 新功能
- **fix**: 错误修复
- **docs**: 文档更新
- **style**: 代码风格修改（不影响功能）
- **refactor**: 代码重构
- **perf**: 性能改进
- **test**: 添加或修改测试
- **chore**: 构建过程、依赖管理等

### 示例

```
feat(chat): add message export functionality

- Add export button to conversation view
- Support multiple export formats (txt, json, pdf)
- Add export settings modal

Closes #123
```

## 测试

在提交 PR 之前，确保你的更改已经过测试：

### 后端测试

```bash
cd backend
pytest

# 或运行特定测试
pytest tests/test_auth.py -v
```

### 前端测试

```bash
cd frontend
npm test
```

## 文档

- 更新 README.md 以反映任何 API 更改
- 添加注释来解释复杂逻辑
- 更新 DEPLOYMENT.md 如果有部署相关更改
- 添加代码示例来展示新功能

## 报告问题

使用 GitHub Issues 报告问题：

1. **搜索** 现有 issues
2. **创建新 Issue** 如果问题不存在
3. **提供详细信息**：
   - 问题描述
   - 复现步骤
   - 预期行为
   - 实际行为
   - 环境信息（OS、浏览器等）

## 功能请求

提交功能请求时，请包括：

1. **用例**: 为什么需要这个功能
2. **设计**: 功能应该如何工作
3. **示例**: 如何使用这个功能
4. **潜在问题**: 可能的副作用或困难

## 审查流程

1. 至少一位维护者将审查你的 PR
2. 可能需要进行更改或澄清
3. 通过了所有检查后将被合并
4. 你的贡献将被确认

## 分支保护规则

- `main` 分支受保护
- PR 需要至少 1 个审查批准
- 必须通过所有 CI/CD 检查
- 代码必须是最新的

## 依赖管理

### 添加后端依赖

```bash
cd backend
source venv/bin/activate
pip install package-name
pip freeze > requirements.txt
```

### 添加前端依赖

```bash
cd frontend
npm install package-name
```

避免添加不必要的依赖。

## 发布流程

1. 版本号遵循 Semantic Versioning (MAJOR.MINOR.PATCH)
2. 更新 CHANGELOG.md
3. 创建版本标签
4. 发布到 PyPI（后端）和 npm（前端）

## 获取帮助

- 查看 [Discussions](https://github.com/your-repo/discussions)
- 加入我们的社区
- 联系维护者

## 许可证

通过提交贡献，你同意在项目的 MIT 许可证下发布你的代码。

## 致谢

所有贡献者将在 CONTRIBUTORS.md 中被致谢。

感谢你的贡献！🎉
