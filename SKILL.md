# jobpilot · 自动化求职工作流（从选岗到复盘）

用 AI Agent 把琐碎求职步骤自动化：建一张「求职进度表」，设置定时任务，自动抓取岗位/JD 入库、按 JD 定向优化简历、生成模拟面试题库、面试后记录问答与卡壳点并定时复盘。

## 触发条件

用户表达「帮我找工作 / 求职 / 准备面试 / 优化简历投某个岗位 / 复盘面试」，并希望用一个流程把选岗→投递→面试→复盘串起来。

## 前置

- Python 3.8+，`pip install -e .` 得到 `jp` 命令（零第三方依赖）。
- 简历文本放在 `~/.jobpilot/resume.txt`（或每次用 `--resume` 指定）。
- 岗位来源：`jp discover --command "<你自备的命令>"`，该命令 stdout 须输出岗位 JSON 数组，每项含 `title`、`company`，可选 `location`/`url`/`jd`/`notes`。无现成来源时先手动 `jp add`。

> 诚实边界：本技能不伪造爬取招聘网站、不代登录投递。爬站/投递由用户自备来源命令或手动完成，技能负责入库、去重、四步编排与复盘脚手架。

## 工作流（四步）

### 1️⃣ 自动找岗位
```bash
jp discover --command "<fetcher>"    # 或 jp discover --file jobs.json
jp list --status new
```
向用户确认候选岗位，必要时 `jp add` 补录。JD 文本尽量完整，命中更准。

### 2️⃣ 定向优化简历 + 投递
```bash
jp tailor <job_id> --resume ~/resume.txt   # 产出命中项 + 技能缺口 + 改写建议草稿
```
把草稿要点转述给用户，按其反馈打磨简历；用户确认已投递后：
```bash
jp advance <job_id> applied
```

### 3️⃣ 模拟面试
```bash
jp question-bank <job_id> --resume ~/resume.txt
```
输出技术/项目/行为/动机四类题库。可逐题让用户自答、再给点评；进入面试环节后 `jp advance <job_id> interview`（`jp interview` 也会自动推进）。

### 4️⃣ 定期复盘
每轮面完记录问答与卡壳点（JSON 一律走 `--*-file`，别在命令行内联，防 PowerShell 吞引号）：
```bash
jp interview <job_id> --round 1面 --qa-file qa.json --blockers-file blockers.json
jp review --since 14      # 高频卡壳清单 + 复盘结论 + 下一步
jp stats                  # 漏斗：面试率 / offer 率
```
拿到结果 `jp advance <id> offer` 或 `rejected`。

### 定时任务
```bash
jp schedule --interval 3 --command "<fetcher>"
```
把生成的 cron / Windows schtasks 命令交给用户，由其自行注册，实现「自动发现 + 自动复盘」。

## 反馈给用户

每步转述关键字段：`discover` 的 added/deduped；`tailor` 的 hit/gap；`question-bank` 的分类与题数；`review` 的 top_blockers 与 conclusion。产物文件落在 `~/.jobpilot/`（tailor_*.md / qbank_*.md / review_*.md / progress.md）。

## 约束

- 一次只服务一位求职者；进度表是个人数据，默认存本机 `~/.jobpilot/`。
- 技能命中与题库是脚手架，最终简历与回答由人把关。
