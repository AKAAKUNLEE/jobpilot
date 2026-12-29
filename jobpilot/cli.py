"""jobpilot.cli — 命令行入口（jp）。

子命令对应文章四步：
  discover   ① 抓取岗位/JD 入库（--command 来源命令 / --file JSON）
  add        手动加一条岗位
  list       查看进度表      advance  推进状态（applied/interview/offer/...）
  tailor     ② 按JD优化简历草稿
  question-bank ③ 生成面试题库
  interview  ④ 记录面试问答与卡壳点
  review     ④ 汇总复盘        stats   漏斗统计
  export     导出进度表 md     schedule 生成定时任务命令
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, tracker as T


def _load_json_arg(inline: str | None, file: str | None) -> object | None:
    if file:
        return json.load(open(file, encoding="utf-8"))
    if inline:
        return json.loads(inline)
    return None


def _p(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_discover(a):
    tr = T.open_tracker()
    jobs = _load_json_arg(a.jobs, a.file)
    res = tr.discover(command=a.command, jobs=jobs)
    _p(res)
    return 0


def cmd_add(a):
    tr = T.open_tracker()
    _p(tr.add_job(a.title, a.company, a.location or "", a.url or "", a.jd or "", "manual", a.notes or ""))
    return 0


def cmd_list(a):
    tr = T.open_tracker()
    _p(tr.list_jobs(a.status))
    return 0


def cmd_advance(a):
    tr = T.open_tracker()
    _p(tr.advance(a.id, a.to, a.note or ""))
    return 0


def cmd_tailor(a):
    tr = T.open_tracker()
    _p(tr.tailor(a.id, resume_path=a.resume, resume_text=a.resume_text))
    return 0


def cmd_qb(a):
    tr = T.open_tracker()
    _p(tr.question_bank(a.id, resume_path=a.resume, resume_text=a.resume_text, limit_per_cat=a.limit))
    return 0


def cmd_interview(a):
    tr = T.open_tracker()
    qa = _load_json_arg(a.qa, a.qa_file) or []
    blockers = _load_json_arg(a.blockers, a.blockers_file) or []
    _p(tr.log_interview(a.id, a.round, qa, blockers, a.notes or "", a.date))
    return 0


def cmd_review(a):
    tr = T.open_tracker()
    _p(tr.review(since_days=a.since))
    return 0


def cmd_stats(a):
    _p(T.open_tracker().stats())
    return 0


def cmd_export(a):
    _p({"ok": True, "path": T.open_tracker().export_markdown()})
    return 0


def cmd_schedule(a):
    _p(T.open_tracker().schedule(interval_days=a.interval, command=a.command))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="jp", description="求职自动驾驶 · 从选岗到复盘")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("discover", help="① 抓取岗位/JD 入库")
    d.add_argument("--command", help="来源命令，stdout 输出岗位 JSON 数组")
    d.add_argument("--file", help="从 JSON 文件读岗位列表")
    d.add_argument("--jobs", help="内联岗位 JSON 数组")
    d.set_defaults(func=cmd_discover)

    a = sub.add_parser("add", help="手动加一条岗位")
    for f in ("title", "company", "location", "url", "jd", "notes"):
        a.add_argument("--" + f)
    a.set_defaults(func=cmd_add)

    l = sub.add_parser("list", help="查看进度表")
    l.add_argument("--status", choices=T.STATUS)
    l.set_defaults(func=cmd_list)

    v = sub.add_parser("advance", help="推进状态")
    v.add_argument("id", type=int)
    v.add_argument("to", choices=T.STATUS)
    v.add_argument("--note")
    v.set_defaults(func=cmd_advance)

    t = sub.add_parser("tailor", help="② 按JD优化简历")
    t.add_argument("id", type=int)
    t.add_argument("--resume", help="简历文本文件路径（默认 ~/.jobpilot/resume.txt）")
    t.add_argument("--resume-text", help="内联简历文本")
    t.set_defaults(func=cmd_tailor)

    q = sub.add_parser("question-bank", help="③ 生成面试题库")
    q.add_argument("id", type=int)
    q.add_argument("--resume")
    q.add_argument("--resume-text")
    q.add_argument("--limit", type=int, default=2)
    q.set_defaults(func=cmd_qb)

    i = sub.add_parser("interview", help="④ 记录面试问答/卡壳点")
    i.add_argument("id", type=int)
    i.add_argument("--round", default="1面")
    i.add_argument("--qa", help="内联问答 JSON 数组")
    i.add_argument("--qa-file", help="问答 JSON 文件")
    i.add_argument("--blockers", help="内联卡壳点 JSON 数组")
    i.add_argument("--blockers-file", help="卡壳点 JSON 文件")
    i.add_argument("--notes")
    i.add_argument("--date")
    i.set_defaults(func=cmd_interview)

    r = sub.add_parser("review", help="④ 汇总复盘")
    r.add_argument("--since", type=int, default=0, help="只看近 N 天")
    r.set_defaults(func=cmd_review)

    s = sub.add_parser("stats", help="漏斗统计")
    s.set_defaults(func=cmd_stats)

    e = sub.add_parser("export", help="导出进度表 md")
    e.set_defaults(func=cmd_export)

    sc = sub.add_parser("schedule", help="生成定时任务命令")
    sc.add_argument("--interval", type=int, default=3, help="每 N 天跑一次")
    sc.add_argument("--command", help="discover 来源命令，写进定时任务")
    sc.set_defaults(func=cmd_schedule)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
