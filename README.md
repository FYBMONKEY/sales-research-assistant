# 电销客户调研与话术助手

一款面向电销团队的本地 Python 桌面应用。在致电陌生企业负责人之前，它会通过 Tavily 发现和提取公开信息，使用 DeepSeek 完成受约束的事实提取、企业阶段判断、竞争对手筛选与销售话术生成，并输出带可点击原始信源的单文件 HTML 报告。

软件不会执行 GEO 诊断。GEO 仅作为电话沟通中可自然转入的后续服务话题。

## 已实现功能

- 单客户调研：企业名称必填，负责人选填。
- 批量调研：支持 TXT、CSV、JSON 和直接粘贴，单家公司失败不影响后续任务。
- 完整研究流水线：身份确认、业务与近期动作、竞对发现和资格判断、Top 3 竞对逐家研究、横向分析、行业 playbook、销售话术、HTML 报告。
- 结构化事实：DeepSeek 只输出 JSON，使用 Pydantic 校验，格式错误时有限重试。
- 信源追溯：URL 去重、统一 `S001` 编号、来源类型、查询词、时间和支持内容；HTML 中可点击原网页。
- 中间数据：每个任务在输出目录的 `_debug` 子目录保留各阶段 JSON。
- 后台执行：研究任务运行在 `QThread`，界面不会因网络请求卡死，并支持安全取消。
- 历史记录：扫描输出目录中的既有 HTML 报告并打开。
- 本地设置：API Key 使用密码输入框，保存到已被 Git 忽略的 `.env`。

## 环境要求

- Windows 10/11
- Python 3.12
- Tavily API Key
- DeepSeek API Key

## 安装

在项目根目录打开 PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip -i https://mirrors.aliyun.com/pypi/simple/
python -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

如果系统 `python` 不是 3.12，请用本机 Python 3.12 的完整路径创建虚拟环境。

## 首次配置

1. 运行应用后打开左侧“设置”。
2. 填写 `Tavily API Key`。
3. 填写 `DeepSeek API Key`。
4. `DeepSeek Base URL` 保持默认 `https://api.deepseek.com`，模型默认 `deepseek-chat`；如你的账号使用其他兼容端点或模型，可在此统一修改。
5. 选择报告输出目录，分别点击“测试 Tavily”和“测试 DeepSeek”，最后保存。

也可以复制 `.env.example` 为 `.env` 后手工填写。请勿提交真实 Key。

## 运行

```powershell
.\.venv\Scripts\python.exe main.py
```

或在已激活虚拟环境后：

```powershell
python main.py
```

## 批量文件格式

最简单的 TXT/粘贴格式：

```text
深圳某某自动化科技有限公司 | 张总
广州某某科技有限公司 | 李总
```

CSV 可使用 `company_name,contact_name` 或 `公司名称,负责人` 表头。JSON 示例：

```json
[
  {"company_name": "深圳某某自动化科技有限公司", "contact_name": "张总"}
]
```

## 测试

测试不会调用真实 API：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 目录概览

```text
app/
  models/       Pydantic 核心数据模型
  playbooks/    6 套行业话术模板
  prompts/      结构化提示词
  reports/      Jinja2 单文件 HTML 模板
  services/     Tavily、DeepSeek、竞对、报告与研究流水线
  ui/           PySide6 页面和主窗口
  utils/        文件名、JSON 与客户列表解析
  workers/      后台线程任务
outputs/        默认报告输出目录
tests/          核心单元与模拟流水线测试
main.py         应用入口
```

## 第一版限制

- 依赖 Tavily 与 DeepSeek 的网络可用性、额度和公开网页可检索性；没有 Key 时不能执行真实调研。
- 批量任务当前按公司串行执行，以控制 API 并发、费用和限流风险。
- 第一版不解析复杂 Excel，也不生成批次 `index.html`。
- 取消操作会等待正在执行的单次网络请求返回或超时后生效。
- 竞对不足三家时会如实少列，不会为了凑数降低证据标准。
- 公开信息可能过期、缺失或存在歧义；报告已保留原网页链接，关键事实仍应由销售人员复核。

