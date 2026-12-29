"""jobpilot.server — MCP server（FastMCP）。

暴露工具（对应文章四步 + 进度管理）：
  discover_jobs / add_job / list_jobs / advance_status
  tailor_resume / question_bank / log_interview / review_jobs
  job_stats / make_schedule
"""

from __future__ import annotations

import json

from . import __version__, tracker as T

try:
    from mcp.server.fastmcp import FastMCP
except Exception as e:  # noqa: BLE001
    raise SystemExit("需要 mcp： pip install mcp （{}）".format(e))

mcp = FastMCP("jobpilot")


def _tr():
    return T.open_tracker()


@mcp.tool()
def discover_jobs(command: str = "", jobs_json: str = "[]") -> str:
    """① 抓取岗位/JD 入库。jobs_json=岗位JSON数组字符串（每项含 title,company[,location,url,jd]）；
    或给 command 由工具执行来源命令读取其 stdout 的 JSON 数组。按 岗位+公司 去重。"""
    jobs = json.loads(jobs_json) if jobs_json.strip() not in ("", "[]") else None
    return json.dumps(_tr().discover(command=command or None, jobs=jobs), ensure_ascii=False)


@mcp.tool()
def add_job(title: str, company: str, location: str = "", url: str = "", jd: str = "", notes: str = "") -> str:
    """手动新增一条岗位到进度表。"""
    return json.dumps(_tr().add_job(title, company, location, url, jd, "manual", notes), ensure_ascii=False)


@mcp.tool()
def list_jobs(status: str = "") -> str:
    """查看求职进度表，可按状态过滤：new/applied/interview/offer/rejected/dropped。"""
    return json.dumps(_tr().list_jobs(status or None), ensure_ascii=False)


@mcp.tool()
def advance_status(job_id: int, to: str, note: str = "") -> str:
    """推进某岗位状态（四步流转）。非法流转会返回错误说明。"""
    try:
        return json.dumps(_tr().advance(job_id, to, note), ensure_ascii=False)
    except ValueError as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)


@mcp.tool()
def tailor_resume(job_id: int, resume_text: str = "", resume_path: str = "") -> str:
    """② 按 JD 命中简历技能，输出定向优化草稿（命中项 + 缺口项 + 改写建议）。"""
    return json.dumps(_tr().tailor(job_id, resume_path or None, resume_text or None), ensure_ascii=False)


@mcp.tool()
def question_bank(job_id: int, resume_text: str = "", resume_path: str = "", limit: int = 2) -> str:
    """③ 依 JD + 简历生成分类面试题库（技术/项目/行为/动机），用于模拟面试。"""
    return json.dumps(_tr().question_bank(job_id, resume_path or None, resume_text or None, limit), ensure_ascii=False)


@mcp.tool()
def log_interview(job_id: int, round: str = "1面", qa_json: str = "[]", blockers_json: str = "[]",
                  notes: str = "", date: str = "") -> str:
    """④ 记录一次面试的问答(qa_json数组)与卡壳点(blockers_json数组)。在投岗位会自动进入面试态。"""
    qa = json.loads(qa_json) if qa_json.strip() not in ("", "[]") else []
    blockers = json.loads(blockers_json) if blockers_json.strip() not in ("", "[]") else []
    return json.dumps(_tr().log_interview(job_id, round, qa, blockers, notes, date or None), ensure_ascii=False)


@mcp.tool()
def review_jobs(since_days: int = 0) -> str:
    """④ 汇总历次面试问答与卡壳点，输出高频卡壳清单与复盘结论。since_days>0 只看近期。"""
    return json.dumps(_tr().review(since_days=since_days), ensure_ascii=False)


@mcp.tool()
def job_stats() -> str:
    """求职漏斗统计：各状态岗位数、进入面试率、offer率。"""
    return json.dumps(_tr().stats(), ensure_ascii=False)


@mcp.tool()
def make_schedule(interval_days: int = 3, command: str = "") -> str:
    """生成定时任务命令（cron + Windows schtasks），对应「设置定时任务自动发现+自动复盘」。"""
    return json.dumps(_tr().schedule(interval_days=interval_days, command=command or None), ensure_ascii=False)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
