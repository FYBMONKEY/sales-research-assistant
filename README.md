<div align="center">

# 电销客户调研与话术助手

**输入任意目标企业名称，自动完成公开信息检索、客户画像、竞对研究与销售话术生成，输出每条结论都可追溯信源的 HTML 销售作战报告。**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows&logoColor=white)](#环境要求)
[![License](https://img.shields.io/badge/License-MIT-356451)](LICENSE)

</div>

![调研任务执行界面](docs/images/research-running.png)

## 项目简介

电销客户调研与话术助手是一款通用的企业公开信息调研与销售沟通辅助工具，面向销售、BD、售前、商务拓展以及需要快速了解目标企业的使用者。

它不限定企业所在行业，也不绑定某一种固定产品、咨询方向或营销场景。在电话沟通、陌拜、商务会议或客户拜访之前，只需输入企业全称，应用便会使用 Tavily 检索并提取公开网页信息，再通过 DeepSeek 完成结构化分析，最终生成一份可以直接辅助销售沟通的作战报告。

它重点解决三个问题：

- **调研耗时长**：把企业身份确认、业务研究、近期动作和竞对分析串成自动化流程。
- **信息真假难核验**：事实、判断和竞对结论均保留公开网页信源，正文引用可以直接点击核验。
- **研究结果不会用**：将研究信息进一步整理为开场话术、探需问题、同行切入、异议处理和邀约话术。

> [!IMPORTANT]
> 本项目是一款通用调研与销售辅助工具，不针对特定行业或特定服务方向。研究结果来自公开网页与模型分析，关键结论仍应由使用者人工复核。

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 单客户调研 | 输入企业全称，负责人可选，实时展示阶段进度和研究日志 |
| 批量调研 | 支持 TXT、CSV、JSON 和直接粘贴；单家公司失败不会中断整个批次 |
| 企业画像 | 提取主营业务、产品、解决方案、客户类型、重点行业、业务模式和市场范围 |
| 近期动作 | 研究新产品、合作、展会、招聘、扩产、融资、出海和市场拓展信号 |
| 竞对研究 | 先识别并验证竞对，再研究最多 3 家有公开证据支持的主要竞争对手 |
| 横向分析 | 从核心业务、产品布局、重点行业、客户案例、市场范围等维度进行对比 |
| 销售话术 | 生成 30 秒开场、探需问题、竞对过渡、业务价值切入、异议处理和会议邀约 |
| 可追溯报告 | 输出单文件 HTML；文字默认链接首要信源，多信源结论同时保留全部引用角标 |
| 本地工作区 | 提供历史记录、输出目录管理、API 连通性测试和任务取消 |

## 工作流程

```mermaid
flowchart LR
    A[输入企业名称] --> B[企业身份确认]
    B --> C[业务与近期动作研究]
    C --> D[竞争对手识别]
    D --> E[Top 3 竞对研究]
    E --> F[商业对比分析]
    F --> G[行业话术匹配]
    G --> H[电话话术生成]
    H --> I[HTML 作战报告]
```

完整任务包含 9 个阶段：

1. 企业身份确认
2. 客户业务研究
3. 客户近期动作
4. 竞争对手识别
5. 竞争对手研究
6. 商业对比分析
7. 行业话术匹配
8. 电话话术生成
9. HTML 报告生成

## 界面预览

### 调研完成

任务完成后会保留完整执行日志，并可直接打开 HTML 报告或所在文件夹。

![调研完成提示](docs/images/research-complete.png)

### 销售作战报告

报告优先展示销售真正需要的信息：客户定位、当前阶段、推荐谈话主题、竞对观察、横向对比和可复制电话话术。所有公开事实均尽量保留原网页入口。

![HTML 销售作战报告](docs/images/report-preview.png)

### 历史记录与本地设置

| 历史报告管理 | API 与运行配置 |
| --- | --- |
| ![历史记录](docs/images/history.png) | ![本地设置](docs/images/settings.png) |

## 环境要求

- Windows 10 或 Windows 11
- Python 3.12
- Tavily API Key
- DeepSeek API Key

当前版本是本地桌面版，未提供 Web 服务或云端多用户部署。

## 获取 API Key

### Tavily

1. 打开 [Tavily 控制台](https://app.tavily.com/) 注册账号。
2. 在控制台创建并复制 API Key。
3. 打开软件“设置”页面，填写 `Tavily API Key`。

根据 [Tavily 官方 Credits & Pricing 文档](https://docs.tavily.com/documentation/api-credits)，免费 Researcher 套餐目前每月提供 **1,000 API Credits**，无需信用卡：

- Basic Search 每次消耗 1 Credit。
- Advanced Search 每次消耗 2 Credits。
- 页面正文提取也会根据成功提取数量消耗 Credits。

本项目为了提高研究质量使用 Advanced Search，并会提取高相关页面正文。因此一次完整企业调研会产生多次搜索和提取请求，**1,000 Credits 不等于可以完整调研 1,000 家企业**。免费额度与计费规则可能调整，请以 Tavily 官方页面为准。

### DeepSeek

1. 打开 [DeepSeek 开放平台](https://platform.deepseek.com/) 注册或登录。
2. 在平台中创建 API Key；官方说明可参阅 [DeepSeek API 文档](https://api-docs.deepseek.com/api/deepseek-api/)。
3. 将 Key 填入软件“设置”页面。
4. Base URL 默认使用 `https://api.deepseek.com`；模型名称可以根据账号当前支持情况修改。

DeepSeek API 按官方平台规则计费，运行批量调研前建议先查看余额与用量。

## 安装

在 PowerShell 中执行：

```powershell
git clone https://github.com/FYBMONKEY/sales-research-assistant.git
cd sales-research-assistant

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -U pip -i https://mirrors.aliyun.com/pypi/simple/
python -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/
```

如果系统默认的 `python` 不是 3.12，请使用 Python 3.12 的完整路径创建虚拟环境。

## 首次配置

1. 启动应用。
2. 打开左侧“设置”。
3. 分别填写 Tavily 与 DeepSeek API Key。
4. 根据需要修改 DeepSeek Base URL、模型名称、报告目录和网络超时。
5. 分别点击“测试 Tavily”和“测试 DeepSeek”。
6. 点击“保存设置”。

API Key 会保存到项目根目录下的 `.env`，该文件已经加入 `.gitignore`。非敏感偏好保存在同样被忽略的 `settings.local.json` 中。

也可以复制 `.env.example` 为 `.env` 后手工填写：

```dotenv
TAVILY_API_KEY=
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
OUTPUT_DIR=outputs
```

> [!WARNING]
> 不要把真实 API Key 写进源代码、截图或提交到 Git。若 Key 曾被公开，应立即前往对应平台撤销并重新生成。

## 运行

```powershell
.\.venv\Scripts\python.exe main.py
```

或在虚拟环境已激活时运行：

```powershell
python main.py
```

## 批量文件格式

TXT 或直接粘贴：

```text
深圳某某自动化科技有限公司 | 张总
广州某某科技有限公司 | 李总
```

CSV 可以使用 `company_name,contact_name` 或 `公司名称,负责人` 表头。

JSON 示例：

```json
[
  {"company_name": "深圳某某自动化科技有限公司", "contact_name": "张总"}
]
```

## 数据与隐私

- API Key 仅保存在本机 `.env` 文件中，不会写入生成报告。
- `outputs/`、`.env` 和 `settings.local.json` 默认不会被 Git 跟踪。
- 生成的 HTML、结构化 JSON 和阶段调试数据均保存在本地输出目录。
- 为完成研究，企业名称、搜索词以及提取到的公开网页内容会按功能需要发送给 Tavily 和 DeepSeek API。
- 请勿将客户内部资料、个人隐私或其他非公开敏感数据作为查询内容。
- 开源仓库只包含程序、提示词模板和演示截图，不包含真实 API Key 或生成报告文件。

## 技术架构

当前 V1 保留 PySide6 界面、后台 Worker 与 `ResearchService` 的稳定调用边界，内部研究流水线升级为 LangGraph 的确定性、有状态工作流。节点及其连线由代码显式定义，执行顺序与条件分支可预测，属于固定的业务流程编排。

```mermaid
flowchart TB
    UI["PySide6 UI"] --> Worker["QThread Worker"]
    Worker --> Facade["ResearchService Facade"]
    Facade --> Graph["LangGraph StateGraph"]
    Graph --> Nodes["Research Nodes"]
    Nodes --> Services["Existing Tavily / DeepSeek / services"]
    Services --> Models["Pydantic structured validation"]
    Models --> Report["Jinja2 HTML report"]

    subgraph CompetitorFlow["StateGraph 内的竞对研究流程"]
        direction LR
        Discovery["competitor_discovery"] --> CompetitorResearch["competitor_research subgraph"]
        CompetitorResearch --> CompetitiveAnalysis["competitive_analysis"]
    end

    Graph --> Discovery
    CompetitiveAnalysis --> Nodes
```

- **State / Runtime 分离**：`ResearchState` 只保存可序列化、可恢复的业务数据；`ResearchRuntime` 持有 Tavily、DeepSeek 等服务实例，以及回调、取消信号等仅在本次运行中有效的依赖，运行时对象不会写入检查点。
- **SQLite 检查点**：LangGraph 将工作流检查点持久化到本地 `data/langgraph_checkpoints.sqlite`；每次调研创建独立的 UUID `thread_id`，隔离不同任务的状态并为中断恢复提供稳定标识。数据库及其 WAL/SHM 文件已被 Git 忽略。
- **确定性编排**：企业研究、近期动作、竞对发现、竞对研究子图、竞争分析、话术与报告节点按显式边执行；竞对链路固定为 `competitor_discovery` → `competitor_research subgraph` → `competitive_analysis`。
- **V1 兼容边界**：UI 和 Worker 仍通过 `ResearchService` Facade 发起任务，既有 Tavily、DeepSeek、竞对、话术与报告服务继续复用，升级集中在流程编排层。

竞对地域范围遵循以下规则：

1. **默认全国**：未指定范围时使用“全国（中国市场）”，保持原有任务行为；也可选择全球、指定省市或最多 10 个自定义地区。
2. **只影响竞对相关判断**：地域约束只进入竞对发现、地区资格判断、竞对二次研究和竞争分析的范围说明；企业身份确认、目标企业业务研究、近期动作、Playbook 与销售话术的原有语义不受影响；报告节点仅展示已生成的结构化范围结果，主 StateGraph 仍为固定的 9 个节点。
3. **依据实际竞争判断**：地区匹配优先采用官方市场覆盖、总部或分支、当地客户案例、项目合作、渠道、销售或招聘活动等公开证据；注册地址或一次展会信息不能单独证明当地存在实际竞争。
4. **证据不足才逐级扩圈**：启用扩圈后，市级范围依次扩大到省级、全国，自定义或省级范围可扩大到全国；每一级不足 3 家时才继续，已经确认的窄范围竞对会保留并优先展示。
5. **全球检索有界且双语**：全球模式同时使用中文与英文关键词，但对关键词数量、单轮搜索量和最多 3 家竞对保持硬上限；执行仍为串行，不增加 Graph 级重试或并发调用。
6. **报告可追溯**：报告记录请求范围、最终有效范围、是否扩圈及扩圈路径，并为每家竞对展示匹配地区、匹配类型、地区判断依据和对应公开信源。
7. **省市数据位于本地**：省级地区与地级市列表随应用提供，不调用地图或地址 API，不需要新的 API Key，也不产生额外查询费用。
8. **批量范围统一**：批量调研页选择一份竞对地域配置，该配置作用于当前整个批次；公司仍逐家串行执行并保持失败隔离。

```text
app/
  graph/        LangGraph State、Runtime、节点、子图与 SQLite 检查点
  models/       Pydantic 核心数据模型
  playbooks/    制造业、SaaS、教育、医疗等行业话术模板
  prompts/      结构化研究与销售分析 Prompt
  reports/      Jinja2 单文件 HTML 报告模板
  services/     Tavily、DeepSeek、竞对、报告与研究流水线
  ui/           PySide6 页面、组件与样式
  utils/        文件名、JSON 与客户列表解析
  workers/      QThread 后台研究任务
docs/images/    README 演示截图
outputs/        默认本地报告目录，仅提交 .gitkeep
tests/          单元测试与模拟研究流水线
main.py         应用入口
```

主要技术：

- PySide6：桌面界面
- LangGraph：确定性有状态研究工作流与竞对研究子图
- SQLite：LangGraph 本地检查点持久化
- Tavily Python SDK：公开网页搜索与正文提取
- OpenAI Python SDK：调用 DeepSeek 的 OpenAI 兼容 API
- Pydantic：结构化数据校验
- Jinja2：生成独立 HTML 报告
- QThread：后台任务与安全取消

## 测试

测试使用模拟数据，不会调用真实 API：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 当前限制

- 研究质量依赖搜索结果、公开网页可访问性以及模型输出质量。
- 一次完整调研会发起多次 Tavily 和 DeepSeek 请求，请关注免费额度、余额和限流。
- 批量任务当前按企业串行执行，以控制并发、费用和 API 限流风险。
- 第一版不解析复杂 Excel，也不生成批次汇总页。
- 取消任务需要等待正在执行的单次网络请求返回或超时。
- 竞对不足三家时会如实少列，不会为了凑数降低证据标准。
- 公开信息可能过期、缺失或存在歧义，正式外联前请核对关键事实。

## 贡献

欢迎提交 Issue 和 Pull Request。建议在提交前：

1. 不要包含 `.env`、API Key、真实客户报告或本地配置。
2. 运行全部测试。
3. 说明修改目的、验证方式和可能影响的功能。

## 开源许可

本项目使用 [MIT License](LICENSE)。你可以在保留版权和许可声明的前提下使用、修改和分发代码。
