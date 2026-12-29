# jobpilot · 求职自动驾驶

> 从选岗到复盘，让 Agent 当你的求职小助理。

复刻「自动化求职」工作流：一张**求职进度表**串起四步——

1. **自动找岗位** 抓取合适岗位 / JD 入库（来源可插拔、自动去重）
2. **自动投递 / 定向优化简历** 按 JD 命中简历技能，给出优化草稿与缺口，推进进度
3. **模拟面试** 依 JD + 简历自动生成分类面试题库（技术 / 项目 / 行为 / 动机）
4. **定期复盘** 记录每轮面试问答与卡壳点，定时汇总高频卡壳与复盘结论，越面越有底

一套核心引擎，三种交付形态：**CLI（`jp`）** / **MCP server** / **CodeBuddy·Agent Skill**。

> 分支：`main` 含全部代码；`cli` / `mcp` / `skill` 各只含对应交付物 + 共享核心 + 专属 README。

## 安装

```bash
git clone https://github.com/AKAAKUNLEE/jobpilot.git
cd jobpilot
pip install -e .          # 得到 jp 命令（零第三方依赖）
pip install -e ".[mcp]"   # 额外装 mcp，得到 jp-mcp
python -m pytest -q       # 离线测试
```

## CLI 用法（四步）

```bash
# ① 发现岗位（来源命令 stdout 输出岗位 JSON 数组；或用 --file / --jobs）
jp discover --command "my-job-fetcher --json"
jp discover --file jobs.json

# 看进度表 / 手动加岗
jp list --status new
jp add --title 后端工程师 --company 腾讯 --jd "Python Go 分布式 K8s"

# ② 定向优化简历（默认读 ~/.jobpilot/resume.txt）
jp tailor 1 --resume ~/resume.txt

# ③ 生成面试题库
jp question-bank 1 --resume ~/resume.txt

# 推进状态：applied → interview → offer/rejected
jp advance 1 applied
jp advance 1 interview

# ④ 记录面试问答与卡壳点（JSON 走文件，避开 PowerShell 吞引号）
jp interview 1 --round 1面 --qa-file qa.json --blockers-file blockers.json
jp review --since 14        # 近 14 天复盘
jp stats                    # 漏斗：进入面试率 / offer 率
jp export                   # 导出 progress.md
jp schedule --interval 3 --command "my-job-fetcher --json"   # 生成定时任务命令
```

## MCP 用法

注册（CodeBuddy `~/.codebuddy/mcp.json` 示例）：

```json
{
  "mcpServers": {
    "jobpilot": { "command": "python", "args": ["-m", "jobpilot.server"] }
  }
}
```

工具：`discover_jobs` `add_job` `list_jobs` `advance_status` `tailor_resume` `question_bank` `log_interview` `review_jobs` `job_stats` `make_schedule`。

## Skill 用法

把仓库（含 `SKILL.md`）放入 `~/.codebuddy/skills/jobpilot/`，对话里说「帮我搞求职，从选岗到复盘」即可触发。详见 `SKILL.md`。

## 进度表结构（SQLite，默认 `~/.jobpilot/tracker.db`）

- `jobs`：岗位（title/company/location/url/jd/source/status 四步状态/notes）
- `interviews`：每轮面试的问答与卡壳点
- `events`：状态流转与操作审计

可用 `JOBPILOT_DB` / `JOBPILOT_HOME` 环境变量自定义位置。

## 边界（诚实说明）

- **不伪造爬站、不代登录投递**。`discover` 的来源命令由你自备（对接招聘 API/RSS/爬虫），工具负责入库、去重与四步编排；投递动作由你完成，`jp advance applied` 记录结果。
- 技能命中基于内置词典 + JD 文本匹配，是**脚手架**而非万能 AI；题库/优化草稿供你二次打磨。
- 定时任务是**生成命令**（cron / Windows schtasks），注册由你执行。

MIT License.
