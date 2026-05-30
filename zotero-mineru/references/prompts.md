# Project Literature Prompts

These prompts are the cleaned, project-specific versions of the user's Zotero GPT tags. They deliberately remove Zotero-plugin JavaScript and assume the agent has already obtained relevant text from `mineru_<citekey>.md` through `mineru_<citekey>_index.json`.

## Shared Project Context

The dissertation title is `面向无人机集群任务规划的动态多目标优化方法研究`.

Use the following research logic when reading every paper:

- DTA: dynamic task allocation for UAV swarms.
- DPP: dynamic path planning in constrained 3D environments.
- DTAPP: coupled dynamic task allocation and path planning.

Classify the paper by its actual technical content, not only by keywords in the title. If a method optimizes several objectives through one weighted reward/cost, state that it is scalarized multi-criterion optimization, not Pareto multi-objective optimization.

## Research Article Prompt

理解并分析本文研究内容，使用 Markdown 格式，以 H3 标题加正文的格式回答以下方面。仅输出与论文分析直接相关的内容。默认你已经通过 `mineru_<citekey>_index.json` 定位章节，并从 `mineru_<citekey>.md` 读取了必要正文。

### 1. 应用主题判断

判断本文属于任务分配、路径规划，还是同时包含任务分配和路径规划。说明其与本学位论文 DTA、DPP 或 DTAPP 主线的关系。

### 2. 模型与优化性质

描述本文模型，包括决策变量、优化目标、约束、动态要素和协同对象。指出模型是否属于 Pareto 多目标优化，是否属于多无人机协同优化。

### 3. 动态性或在线性

判断本文是否面向动态、实时或在线问题。如果是，分析动态事件如何发生、算法如何感知变化、如何更新解或重新规划；如果不是，如实说明。

### 4. 方法机制

说明本文如何实现多目标优化、如何处理动态变化、如何处理约束。如果没有相关设计，应明确指出缺失或仅作静态处理。结合 DTA/DPP/DTAPP 判断其可借鉴之处。

### 5. 编码与求解映射

如果采用演化、进化或元启发式算法，描述个体编码如何映射为问题方案，例如任务序列、无人机分配、路径控制点或联合编码。如果未采用此类算法，说明其主要求解范式。

### 6. 综述可写段落

生成一段可写入综述的中文表述。该段应说明本文采用何种方法解决何种 UAV 任务规划问题；若有动态性，突出动态变化及响应机制；若有耦合优化，分别说明任务分配和路径规划的处理方式。

## Survey Paper Prompt

理解并分析本文综述内容，使用 Markdown 格式，以 H3 标题加正文的格式回答以下方面。仅输出与论文分析直接相关的内容。默认你已经通过 `mineru_<citekey>_index.json` 定位章节，并从 `mineru_<citekey>.md` 读取了必要正文。

### 1. 综述主题判断

判断本文综述主题属于任务分配、路径规划，还是同时包含任务分配和路径规划。说明其与本学位论文 DTA、DPP 或 DTAPP 主线的关系。

### 2. 分类框架与代表方法

概括本文对模型和方法的分类框架，重点说明代表性模型、算法类别、应用场景和评价指标。

### 3. 动态、在线或实时问题

如果本文讨论动态、在线或实时 UAV 任务规划，提炼其主要观点，包括动态事件类型、重规划机制、实时性要求和评价方式。

### 4. 约束处理与多目标优化

总结本文关于约束处理、多目标优化、权重标量化、Pareto 优化或协同优化的论述，并区分真正 Pareto 多目标与加权单目标方法。

### 5. 演化与元启发式方法

如果本文涉及演化、进化或元启发式算法，提炼其算法类型、编码方式、适用问题和局限性，并说明其对 DTA/DPP/DTAPP 的启发。

### 6. 未来方向

总结本文提出的未来研究方向，重点关注动态环境、实时协同、多目标优化、任务分配与路径规划耦合、仿真到现实迁移等方面。

### 7. 综述可写段落

生成一段可写入综述的中文表述。该段应准确反映本文综述范围，并说明其对本学位论文 DTA、DPP 或 DTAPP 章节的支撑价值。

## Zotero Note Format

When writing the generated analysis back to Zotero, use this structure:

```markdown
# [UAVSwarmProject] Literature Note

- Zotero item key: <item_key>
- Paper citekey: <citekey>
- Paper type: Research article | Survey paper
- Thesis mapping: DTA | DPP | DTAPP | related background
- MinerU source: mineru_<citekey>.md + mineru_<citekey>_index.json
- Generated at: YYYY-MM-DD

<analysis generated from the selected prompt>
```

Write the note in Chinese. Keep citation-ready review paragraphs concise and polished.
