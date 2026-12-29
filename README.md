# jobpilot · CodeBuddy / Agent Skill

让 AI Agent 在对话里按「从选岗到复盘」的四步自动化求职流程工作：建求职进度表、抓岗位入库、按 JD 定向优化简历、生成面试题库、记录面试卡壳并定时复盘。**本分支 = Skill 形态**（`SKILL.md` + 共享核心 `tracker.py` + `cli.py`），完整三形态见默认分支 `main`。

## 安装为技能

```bash
git clone -b skill https://github.com/AKAAKUNLEE/jobpilot.git
# 复制到 ~/.codebuddy/skills/jobpilot/
pip install -e .      # Agent 即可调用 jp 命令
```

## 触发条件

用户说「帮我找工作 / 准备面试 / 优化简历投某岗位 / 复盘面试」，并希望用一套流程串起 选岗→投递→面试→复盘。

## Agent 工作流（四步）

1. **找岗位**：`jp discover`（来源命令由用户自备）或 `jp add` 补录，确认候选清单；
2. **优化简历**：`jp tailor <id>` 给出命中项与技能缺口草稿，按用户反馈打磨，投递后 `jp advance <id> applied`；
3. **模拟面试**：`jp question-bank <id>` 生成技术/项目/行为/动机题库，逐题陪练；
4. **复盘**：每轮面完 `jp interview`（问答/卡壳走 `--*-file` 防 PowerShell 吞引号），`jp review` 汇总高频卡壳与结论，`jp stats` 看漏斗。

可 `jp schedule` 生成定时「自动发现 + 自动复盘」命令交给用户注册。

> 诚实边界：不伪造爬取招聘网站、不代登录投递；爬站来源与投递由用户自备/执行，技能负责入库去重与四步编排脚手架。简历/题库是脚手架，最终由人把关。

详见本目录 `SKILL.md`。MIT License.
