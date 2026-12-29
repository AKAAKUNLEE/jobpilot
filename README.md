# jp · 求职自动驾驶（CLI）

命令行管理「求职进度表」，跑通从选岗到复盘四步。**本分支 = CLI 形态**（`cli.py` + 共享核心 `tracker.py`），完整三形态见默认分支 `main`。

## 安装

```bash
git clone -b cli https://github.com/AKAAKUNLEE/jobpilot.git
cd jobpilot
pip install -e .          # 零第三方依赖，得到 jp 命令
python -m pytest -q
```

## 四步命令

```bash
jp discover --command "<岗位来源命令>"   # ① 抓取入库（去重）；或 --file jobs.json
jp add --title 后端 --company 腾讯 --jd "Python Go K8s"

jp tailor 1 --resume ~/resume.txt        # ② 按JD命中技能，产出优化草稿+缺口
jp advance 1 applied
jp advance 1 interview

jp question-bank 1 --resume ~/resume.txt # ③ 生成分类面试题库
jp interview 1 --round 1面 --qa-file qa.json --blockers-file blockers.json  # ④ 记录问答/卡壳
jp review --since 14                     #    复盘：高频卡壳+结论
jp stats                                 #    漏斗：面试率/offer率
jp export                                #    导出 progress.md
jp schedule --interval 3 --command "<来源命令>"  # 生成定时任务命令
```

进度表（SQLite）默认存 `~/.jobpilot/tracker.db`，可用 `JOBPILOT_DB`/`JOBPILOT_HOME` 覆盖；简历默认 `~/.jobpilot/resume.txt`。

> 边界：不伪造爬站、不代登录投递；`discover` 来源命令与投递由你自备/执行，工具负责入库去重与四步编排。

MIT License.
