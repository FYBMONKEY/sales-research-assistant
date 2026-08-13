<div align="center">

# 客户调研助手

**面向销售、BD、售前与客户开发团队的本地桌面工具：输入目标企业，完成公开信息研究、可配置地域的竞对发现、竞争分析与销售沟通建议，并输出带原始信源的 HTML 报告。**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/Desktop-PySide6-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![LangGraph](https://img.shields.io/badge/Workflow-LangGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows&logoColor=white)](#环境要求)
[![License](https://img.shields.io/badge/License-MIT-356451)](LICENSE)

</div>

## 项目简介

客户调研助手是一款“企业公开信息调研与销售沟通辅助工具”。它通过 Tavily 检索和提取公开网页，再使用 DeepSeek 将分散信息整理为企业画像、近期业务动作、竞争对手、横向竞争态势和可执行的销售沟通建议。

应用适合在电话沟通、陌生客户开发、商务会议或客户拜访前使用。使用者只需提供目标企业全称，也可以填写负责人，并按实际销售市场设定竞争对手地域范围。最终结果以本地 HTML 客户研究 / 销售作战报告呈现，关键事实和竞对判断尽量保留可点击的原始信源。

> [!IMPORTANT]
> 研究结果依赖公开网页的覆盖度、时效性以及模型输出质量。它适合作为调研与沟通辅助材料，正式对外联系前仍应人工复核关键事实。

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 单客户调研 | 输入企业全称，负责人可选；实时查看 9 个阶段的进度、搜索、提取与分析日志 |
| 批量调研 | 支持 TXT、CSV、JSON 和直接粘贴；公司逐家执行，单家公司失败不会中断整个批次 |
| 企业画像 | 归纳主营业务、产品与解决方案、客户类型、重点行业、业务模式和市场范围 |
| 近期业务动作 | 研究新产品、合作、展会、招聘、扩产、融资、出海和市场拓展等公开信号 |
| 竞争对手范围 | 支持全国、全球、指定省 / 市和自定义区域，并可在证据不足时逐级扩大范围 |
| 竞对发现与二次研究 | 先按地域与业务证据识别竞对，再对最多 3 家主要竞对进行独立深入研究 |
| 横向竞争分析 | 对比目标企业与竞对的核心业务、产品布局、重点行业、客户案例和市场覆盖 |
| 行业化销售话术 | 匹配内置行业 Playbook，生成开场、探需、同行与 GEO 过渡、异议处理和邀约建议 |
| 可追溯信源 | 有证据支持的事实、分析判断与竞对地域依据尽量关联原始网页；报告正文可直接打开主要信源及多信源引用 |
| HTML 与结构化输出 | 生成独立 HTML 报告、同名 JSON 数据，以及用于排查研究过程的阶段数据 |
| 历史记录 | 从本地输出目录读取既有报告，可直接打开 HTML 或所在文件夹 |
| 本地设置 | 在桌面界面配置 API Key、DeepSeek 服务地址与模型、输出目录和请求超时，并测试连接 |

## 工作流程

主研究流程对应界面中的 9 个可见阶段。竞争对手范围只进入竞对相关环节，不改变目标企业身份、业务和近期动作的研究语义。

```mermaid
flowchart TD
    Input["输入企业名称"] --> Identity["1. 企业身份确认"]
    Identity --> Business["2. 客户业务研究"]
    Business --> Recent["3. 客户近期动作"]
    Recent --> Discovery["4. 竞争对手识别"]
    Scope["竞争对手范围<br/>全国 / 全球 / 省市 / 自定义"] -.-> Discovery
    Discovery --> CompetitorResearch["5. 竞争对手研究"]
    CompetitorResearch --> Comparison["6. 商业对比分析"]
    Comparison --> Playbook["7. 行业话术匹配"]
    Playbook --> Script["8. 话术生成"]
    Script --> Report["9. HTML 报告"]
```

## 界面预览

### 单客户调研与竞对范围

![单客户调研与竞争对手范围](docs/images/single-research-scope.png)

输入目标企业后，可以选择全国、全球、指定省 / 市或自定义区域，并决定在证据不足时是否扩大范围。省市列表由应用本地提供，不需要额外的地图或地址 API。

### 调研执行与实时日志

![调研执行与实时日志](docs/images/research-running.png)

任务运行时，输入与范围控件会被锁定；界面持续展示当前阶段、已完成阶段，以及搜索、正文提取、范围判断和分析日志。取消采用协作式取消，会在当前网络请求返回或超时后停止。

### 历史记录

![历史记录](docs/images/history.png)

历史记录从本地输出目录加载报告元数据，可以按报告打开 HTML，或定位到报告所在文件夹。

### 本地设置

![本地设置](docs/images/settings.png)

设置页统一管理 Tavily、DeepSeek、报告输出目录和请求超时。API Key 默认以密码形式显示，并仅保存在本机配置文件中；当前超时配置用于 DeepSeek 客户端。

## 销售作战报告

每次成功调研会生成可独立打开的 HTML 报告及同名结构化 JSON。报告围绕实际销售准备组织，而不是简单堆叠搜索摘要，主要包括：

- 作战摘要：客户定位、当前阶段、优先切入点与推荐谈话主题；
- 企业画像与客户现状：业务、产品、客户、行业、近期动作及其证据；
- 主要竞争对手：匹配地区、地域判断依据、竞争关系与深入研究结果；
- 横向对比与竞争态势：目标企业和竞对在多个商业维度上的差异；
- 电话作战建议：开场、探需、同行与 GEO 过渡、异议处理和会议邀约；
- 公开信源：正文主信源链接、多信源引用以及完整来源列表。

![HTML 客户研究与销售作战报告](docs/images/report-preview.png)

## 竞对地域范围

竞争对手范围不是只在界面上过滤名称。它会实际参与竞对发现查询、地区资格判断、竞对二次研究、竞争分析的范围上下文，以及报告中的地域证据展示。

| 模式 | 行为 |
| --- | --- |
| 全国 | 默认模式，面向中国市场发现竞对；全国已经是终止层级，不会自动扩大到全球 |
| 全球 | 使用有数量上限的中文与英文检索发现全球竞对；全球模式本身是终止层级 |
| 指定省 / 市 | 可选择某个城市或“全省”；开启扩圈时，城市按“城市 → 所属省全省 → 全国”扩展，全省按“全省 → 全国”扩展 |
| 自定义区域 | 可输入 1～10 个区域，每项最多 30 个字符；开启扩圈时按“自定义区域 → 全国”扩展 |

在指定省 / 市和自定义区域模式下，“证据不足时扩大范围”默认开启；全国和全球已经是终止层级，不显示扩圈选项。每一层累计确认的竞对不足 3 家时才继续到下一层，已经确认的窄范围竞对会保留并优先展示；一旦达到 3 家便停止扩展。关闭该选项后，应用只在请求范围内筛选，因此结果可能少于 3 家。

在城市、省级或自定义区域等窄范围检索轮次中，候选不仅要名称相关，还必须有来自当前轮次、可解析且与该轮地区匹配的公开证据；扩圈后则按新的范围层级继续筛选，并将补充结果标记为来自扩圈。批量调研使用一份范围配置作用于当前整个批次，各公司仍按顺序独立执行。

## 技术架构

项目采用基于 LangGraph 的确定性、状态化多阶段研究工作流。主 `StateGraph` 是与界面 9 个阶段一致的固定线性拓扑；竞对扩圈在 `competitor_discovery` 节点内部完成，竞对深入研究则由独立子图串行处理。

```mermaid
flowchart TB
    UI["PySide6 GUI"] --> Worker["QThread Workers"]
    Worker --> Facade["ResearchService Facade"]
    Facade --> Graph["LangGraph StateGraph"]

    Graph <--> State["ResearchState<br/>可序列化业务状态"]
    Graph --> Nodes["9 个固定 Research Nodes<br/>其中 competitor_research 为编译子图"]
    Nodes -.-> Subgraph["competitor_research 内部<br/>prepare → research_competitors → finish"]

    Runtime["ResearchRuntime<br/>服务 / 回调 / 取消信号"] -.-> Nodes
    Runtime -.-> Subgraph
    Nodes --> Tavily["Tavily Search & Extract"]
    Nodes --> DeepSeek["DeepSeek 结构化分析"]
    Subgraph --> Tavily
    Subgraph --> DeepSeek
    DeepSeek --> Models["Pydantic 结构化模型"]
    Nodes --> Playbook["Playbook Service"]
    Models --> State
    Playbook --> State
    Nodes -.-> ReportNode["report 节点内部"]
    State --> ReportNode
    ReportNode --> ReportService["Report Service + Jinja2"]
    ReportService --> Html["独立 HTML 报告"]
    ReportNode --> Json["同名结构化 JSON"]
    Nodes --> Debug["阶段调试 JSON"]

    Graph <--> Checkpoint["SQLite Checkpointer<br/>UUID thread_id 任务隔离"]
```

- **ResearchService Facade**：保持 UI、单客户 Worker 与批量 Worker 的稳定调用边界，并同步执行同一套研究图。
- **ResearchState**：只保存可标准 JSON 序列化的业务状态，包括来源、企业事实、分析、竞对范围与扩圈路径、竞对结果、话术和报告路径。
- **ResearchRuntime**：提供 Tavily、DeepSeek、竞对、Playbook、报告服务、回调和取消事件；API 客户端、密钥与线程对象不会写入检查点。
- **Research Nodes**：显式定义 9 个主节点和固定边，便于测试阶段顺序、取消边界和外部服务调用契约。
- **Competitor Research Subgraph**：内部固定为 `prepare → research_competitors → finish`，最多 3 家竞对按顺序研究，并隔离单家失败。
- **SQLite Checkpointer**：将工作流状态快照写入本地 `data/langgraph_checkpoints.sqlite`，每次调研使用独立 UUID `thread_id` 隔离状态。当前界面尚未提供选择旧任务并继续执行的恢复入口。
- **Pydantic 与 Jinja2**：Pydantic 约束模型输出和报告数据，Jinja2 将结构化结果渲染为经过转义的独立 HTML 报告。

## 项目结构

```text
app/
├─ config.py       本地配置、API Key 与输出目录设置
├─ data/           随应用提供的中国省市数据
├─ graph/          ResearchState、Runtime、主图、节点、竞对子图和 SQLite 检查点
├─ models/         Pydantic 结构化数据模型与竞对范围模型
├─ playbooks/      制造业、SaaS、教育、医疗等行业话术模板
├─ prompts/        结构化研究、竞对判断与销售沟通 Prompt
├─ reports/        Jinja2 单文件 HTML 报告模板
├─ services/       Tavily、DeepSeek、竞对、范围、报告服务及 ResearchService Facade
├─ ui/             PySide6 页面、组件与样式
├─ utils/          文件命名、JSON 写入与客户列表解析
└─ workers/        QThread 单客户、批量调研与连接测试任务
data/              运行时 LangGraph SQLite 检查点目录，默认不进入 Git
docs/images/       README 演示截图
outputs/           默认本地报告目录，仅提交 .gitkeep
tests/             单元测试、图契约测试与模拟研究流程
.env.example       本地环境变量示例，不包含真实 Key
main.py            桌面应用入口
requirements.txt   Python 依赖
```

`app/data/` 是随代码提交的静态省市数据；根目录 `data/` 用于运行时 SQLite 检查点，两者用途不同。

## 环境要求

- Windows 10 或 Windows 11；
- 推荐 Python 3.12；
- Tavily API Key；
- DeepSeek API Key；
- 可以访问 Tavily、DeepSeek 和公开网页的网络环境。

当前版本是 Windows 本地桌面应用，不提供 Web 服务或云端多用户部署。

## 获取 API Key

### Tavily

1. 打开 [Tavily 控制台](https://app.tavily.com/) 并注册账号；
2. 在控制台创建并复制 API Key；
3. 将 Key 填入应用“设置”页的 `Tavily API Key`。

本项目使用 Tavily 的公开网页搜索和正文提取能力，一次完整调研会产生多次请求。可用额度、计费与限流规则可能变化，请以 [Tavily 官方文档](https://docs.tavily.com/documentation/api-credits) 的当前说明为准。

### DeepSeek

1. 打开 [DeepSeek 开放平台](https://platform.deepseek.com/) 并登录；
2. 创建 API Key，接口说明参见 [DeepSeek API 文档](https://api-docs.deepseek.com/)；
3. 将 Key 填入应用“设置”页的 `DeepSeek API Key`。

应用默认使用 `https://api.deepseek.com` 和 `deepseek-chat`，也可以在设置页调整 Base URL 与模型名。实际可用模型、价格和限流以账号及官方平台当前规则为准。

竞对省市数据内置在本地，不需要额外申请地图或地址服务的 API Key。

## 安装

当前最新版源代码位于 `feature/competitor-scope` 分支。为确保获得 README 所描述的 LangGraph 与竞对地域范围功能，请在 PowerShell 中显式检出该分支：

```powershell
git clone --branch feature/competitor-scope --single-branch https://github.com/FYBMONKEY/sales-research-assistant.git
cd sales-research-assistant

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

如果系统默认 `python` 不是 3.12，请使用 Python 3.12 的可执行文件创建虚拟环境。若 PowerShell 不允许激活脚本，也可以直接使用 `.\.venv\Scripts\python.exe` 执行后续命令。

## 首次配置

1. 启动应用，打开左侧“设置”；
2. 分别填写 Tavily 与 DeepSeek API Key；
3. 按需要调整 DeepSeek Base URL、模型名、默认报告目录和请求超时（当前用于 DeepSeek 客户端）；
4. 点击“测试 Tavily”和“测试 DeepSeek”确认连接；
5. 点击“保存设置”。

API Key 会保存在项目根目录的 `.env`；非敏感偏好也会写入 `settings.local.json`。两者都已加入 `.gitignore`。也可以复制 `.env.example` 为 `.env` 后手动填写：

```dotenv
TAVILY_API_KEY=
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
OUTPUT_DIR=outputs
```

> [!WARNING]
> 不要把真实 API Key 写入源代码、README、截图或 Git 提交。若 Key 曾经公开，应立即在对应平台撤销并重新生成。

## 运行

直接使用虚拟环境中的 Python：

```powershell
.\.venv\Scripts\python.exe main.py
```

虚拟环境已激活时也可以运行：

```powershell
python main.py
```

## 批量文件格式

批量调研页支持直接粘贴客户列表，或导入 TXT、CSV、JSON 文件。负责人为可选字段；页面上选择的一份竞争对手范围配置会作用于当前整个批次。

TXT 或直接粘贴，每行一家公司，可以使用竖线、Tab 或逗号分隔公司和负责人：

```text
深圳某某自动化科技有限公司 | 张总
广州某某软件有限公司 | 李经理
```

CSV 支持 `company_name,contact_name`，也识别“公司名称 / 公司”和“负责人 / 联系人”等表头：

```csv
company_name,contact_name
深圳某某自动化科技有限公司,张总
广州某某软件有限公司,李经理
```

JSON 可以直接使用数组，也可以放在顶层 `customers` 字段中：

```json
[
  {
    "company_name": "深圳某某自动化科技有限公司",
    "contact_name": "张总"
  }
]
```

TXT、CSV 和 JSON 支持常见中文编码；当前不解析复杂 Excel 工作簿。

## 数据与隐私

- API Key 保存在本地 `.env`，不会写入报告或 LangGraph 检查点；非敏感设置保存在 `settings.local.json`。
- `.env`、`settings.local.json`、`outputs/` 和 `data/langgraph_checkpoints.sqlite*` 默认不由 Git 跟踪。
- HTML、结构化 JSON、调试数据和工作流状态快照保存在本地，但其中可能包含企业名称、可选联系人、研究结论和公开网页正文，应按本地业务数据管理。
- 为完成研究，企业名称与搜索词会发送给 Tavily；提取到的公开网页内容、企业名称及可选联系人会按流程需要发送给 DeepSeek。
- 不要输入客户内部资料、个人隐私、未公开合同或其他不适合发送给第三方 API 的敏感信息。
- 提交 Issue 或 Pull Request 前，请再次确认没有包含 `.env`、真实客户报告、检查点数据库或本地设置。

## 测试

仓库测试使用模拟服务和测试数据覆盖解析器、结构化模型、报告渲染、LangGraph 状态与节点契约、SQLite 检查点、竞对扩圈、Worker 和界面行为，不需要调用真实 Tavily 或 DeepSeek API。

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 当前限制

- 研究质量取决于公开网页覆盖、网页可访问性、搜索结果和模型输出，公开信息也可能过期或存在歧义；
- 一次完整调研会发起多次搜索、正文提取和模型调用，耗时及成本与 API 用量、限流和网络状况有关；
- 批量公司、搜索查询和竞对深入研究当前均按顺序执行；批量模式不生成独立的批次汇总报告；
- 取消任务需要等待正在进行的单次网络请求返回或超时，不是瞬时终止；
- 竞对最多展示 3 家；严格范围或证据不足时会如实少列，不为凑数降低证据要求；
- SQLite 已持久化任务状态快照，但当前界面没有恢复历史未完成任务的入口；
- 当前支持 TXT、CSV、JSON 和粘贴列表，不解析复杂 Excel 文件；
- 当前是 Windows 本地桌面应用，没有 Web 版或云端多用户协作能力。

## 贡献

欢迎提交 Issue 和 Pull Request。提交前建议：

1. 运行完整测试；
2. 说明修改目的、验证方式和可能影响；
3. 确保提交中没有 API Key、真实客户数据、生成报告或本地运行产物。

## 开源许可

本项目使用 [MIT License](LICENSE)。
