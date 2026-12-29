# jobpilot · MCP Server

把「自动化求职四步」（选岗→优化简历→模拟面试→复盘）以 MCP 工具形式暴露给 CodeBuddy / Claude Desktop 等 AI 客户端。**本分支 = MCP 形态**（`server.py` + 共享核心 `tracker.py`），完整三形态见默认分支 `main`。

## 安装与注册

```bash
git clone -b mcp https://github.com/AKAAKUNLEE/jobpilot.git
cd jobpilot
pip install -e ".[mcp]"     # 得到 jp-mcp，或 python -m jobpilot.server
```

CodeBuddy `~/.codebuddy/mcp.json`：

```json
{
  "mcpServers": {
    "jobpilot": { "command": "python", "args": ["-m", "jobpilot.server"] }
  }
}
```

## 工具

| 工具 | 作用（对应四步） |
|---|---|
| `discover_jobs` | ① 岗位/JD 入库，按 岗位+公司 去重 |
| `add_job` / `list_jobs` / `advance_status` | 进度表维护与状态流转 |
| `tailor_resume` | ② 按JD命中简历，输出优化草稿+缺口 |
| `question_bank` | ③ 生成分类面试题库 |
| `log_interview` | ④ 记录面试问答与卡壳点 |
| `review_jobs` | ④ 汇总高频卡壳与复盘结论 |
| `job_stats` | 漏斗统计（面试率/offer率） |
| `make_schedule` | 生成定时任务命令（cron/schtasks） |

进度表 SQLite 默认 `~/.jobpilot/tracker.db`，`JOBPILOT_DB`/`JOBPILOT_HOME` 可覆盖。

> 边界：不伪造爬站、不代登录投递；来源命令与投递由用户自备/执行。

MIT License.
