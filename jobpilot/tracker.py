"""jobpilot.tracker — 求职进度表 + 四阶段自动化流程引擎。

复刻「从选岗到复盘」的自动化求职范式，一张进度表（SQLite）串起四步：
  ① discover  抓取岗位/JD 入库（来源命令可插拔，去重）
  ② tailor     按 JD 提取技能命中简历，产出定向优化草稿 + 投递/状态推进
  ③ question_bank  按 JD + 简历生成分类面试题库（模拟面试）
  ④ review     汇总历次面试问答与卡壳点，定时输出复盘结论
另含 stats 漏斗统计、schedule 定时任务命令生成、export 进度表导出。

零第三方依赖（标准库 sqlite3/json/re/datetime）。爬招聘站、真投递由用户自备
来源命令 / 手动执行，本工具不伪造爬站与代投，只管好这张表与四步的脚手架。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sqlite3
import sys
from datetime import datetime, timedelta

STATUS = ["new", "applied", "interview", "offer", "rejected", "dropped"]
_ALLOWED_NEXT = {
    "new": {"applied", "dropped"},
    "applied": {"interview", "rejected", "dropped"},
    "interview": {"offer", "rejected", "dropped"},
    "offer": {"dropped"},
    "rejected": {"dropped", "new"},
    "dropped": {"new"},
}

# ---------------------------------------------------------------- 技能词典（JD 关键词命中）
SKILL_DICT = [
    "Python", "Java", "Go", "C++", "JavaScript", "TypeScript", "Rust", "Kotlin", "Swift",
    "SQL", "MySQL", "PostgreSQL", "Redis", "MongoDB", "Kafka", "Spark", "Flink", "Hadoop",
    "React", "Vue", "Angular", "Node.js", "Spring", "Django", "Flask", "FastAPI", "Gin",
    "Docker", "Kubernetes", "K8s", "Nginx", "Linux", "AWS", "阿里云", "腾讯云", "GCP",
    "机器学习", "深度学习", "LLM", "大模型", "NLP", "CV", "推荐系统", "Transformer",
    "PyTorch", "TensorFlow", "Pandas", "NumPy", "算法", "数据结构", "系统设计",
    "微服务", "分布式", "高并发", "性能优化", "缓存", "消息队列", "CI/CD", "Git",
    "项目管理", "沟通协调", "团队协作", "跨部门", "需求分析", "产品思维", "数据分析",
    "测试", "自动化测试", "安全", "爬虫", "前端", "后端", "全栈", "移动端", "Android", "iOS",
    "英语", "文档", "带团队", "mentor", "ownership", "抗压",
]

_QUESTION_TEMPLATES = {
    "tech": ["请讲讲你在 {skill} 上做过最有挑战的一件事，怎么排查与解决的？",
             "{skill} 的常见坑有哪些？你踩过哪个、最后怎么绕过的？",
             "如果要你用 {skill} 从零搭一个模块，你会怎么设计接口与边界？"],
    "project": ["介绍 {role} 相关的一个项目：目标、你的角色、量化结果。",
                "这个项目里你觉得最难的权衡是什么？如果重来会怎么改？",
                "你的产出如何证明它产生了业务/技术指标上的价值？"],
    "behavior": ["说一次你和同事意见严重分歧的经历，你怎么推进到共识？",
                 "讲一次你在极短 deadline 下交付的经历，你怎么取舍？",
                 "你主动承担职责范围外的事（ownership）的一次，结果如何？"],
    "role": ["你为什么选这个方向/岗位？未来 2-3 年想成为什么样的人？",
             "对我们这类业务的 {role}，你觉得最核心的能力是什么？",
             "如果入职前 90 天，你会给自己定什么目标？"],
}


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def home() -> str:
    h = os.environ.get("JOBPILOT_HOME") or os.path.join(os.path.expanduser("~"), ".jobpilot")
    os.makedirs(h, exist_ok=True)
    return h


def db_path() -> str:
    return os.environ.get("JOBPILOT_DB") or os.path.join(home(), "tracker.db")


_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT, company TEXT, location TEXT, url TEXT, jd TEXT,
  source TEXT DEFAULT 'manual',
  status TEXT DEFAULT 'new',
  notes TEXT,
  created_at TEXT, updated_at TEXT,
  UNIQUE(title, company)
);
CREATE TABLE IF NOT EXISTS interviews(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER, round TEXT, date TEXT,
  qa TEXT, blockers TEXT, notes TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER, action TEXT, detail TEXT, created_at TEXT
);
"""


class Tracker:
    def __init__(self, path: str | None = None):
        self.path = path or db_path()
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        self.db.commit()

    # -------------------------------------------------- 基础 CRUD
    def add_job(self, title, company, location="", url="", jd="", source="manual", notes="") -> dict:
        if not title or not company:
            raise ValueError("title 与 company 必填")
        cur = self.db.cursor()
        try:
            cur.execute(
                "INSERT INTO jobs(title,company,location,url,jd,source,notes,created_at,updated_at)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (title, company, location, url, jd, source, notes, now(), now()))
            jid = cur.lastrowid
            self._event(jid, "add", "{} · {}".format(company, title))
            self.db.commit()
            return self.get_job(jid)
        except sqlite3.IntegrityError:
            self.db.rollback()
            row = self.db.execute("SELECT * FROM jobs WHERE title=? AND company=?", (title, company)).fetchone()
            return {"id": row["id"], "title": title, "company": company, "status": row["status"],
                    "deduped": True}

    def get_job(self, job_id: int) -> dict | None:
        row = self.db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None

    def list_jobs(self, status: str | None = None) -> list[dict]:
        if status:
            rows = self.db.execute("SELECT * FROM jobs WHERE status=? ORDER BY updated_at DESC", (status,)).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM jobs ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def advance(self, job_id: int, to: str, note: str = "") -> dict:
        j = self.get_job(job_id)
        if not j:
            raise ValueError("岗位不存在: {}".format(job_id))
        if to not in STATUS:
            raise ValueError("非法状态: {}，可选 {}".format(to, STATUS))
        if to not in _ALLOWED_NEXT[j["status"]]:
            raise ValueError("不允许的状态转移: {} → {}（{} 之后只能到 {}）".format(
                j["status"], to, j["status"], sorted(_ALLOWED_NEXT[j["status"]])))
        stamp = now()
        self.db.execute("UPDATE jobs SET status=?, updated_at=?, notes=COALESCE(NULLIF(?,''),notes) WHERE id=?",
                        (to, stamp, note, job_id))
        self._event(job_id, "status:{}→{}".format(j["status"], to), note)
        self.db.commit()
        return self.get_job(job_id)

    def _event(self, job_id, action, detail):
        self.db.execute("INSERT INTO events(job_id,action,detail,created_at) VALUES(?,?,?,?)",
                        (job_id, action, detail, now()))

    # -------------------------------------------------- ① discover
    def discover(self, command: str | None = None, jobs: list | None = None) -> dict:
        """从来源命令或已给列表抓取岗位/JD 入库。来源命令 stdout 须输出 JSON 数组，
        每项含 title, company, 及可选 location/url/jd/notes。去重按 (title,company)。"""
        if jobs is None:
            if not command:
                raise ValueError("需提供 --command 来源命令或 jobs 列表")
            out = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120).stdout
            try:
                jobs = json.loads(out)
            except json.JSONDecodeError:
                raise ValueError("来源命令输出不是合法 JSON: {}".format(out[:200]))
        if not isinstance(jobs, list):
            raise ValueError("来源命令应输出 JSON 数组")
        added, dup = [], 0
        for it in jobs:
            if not it.get("title") or not it.get("company"):
                continue
            r = self.add_job(it["title"], it["company"], it.get("location", ""), it.get("url", ""),
                             it.get("jd", ""), source=it.get("source", "command"), notes=it.get("notes", ""))
            if r.get("deduped"):
                dup += 1
            else:
                added.append(r)
        return {"ok": True, "added": len(added), "deduped": dup, "jobs": added}

    # -------------------------------------------------- ② tailor
    def extract_skills(self, text: str) -> list:
        hits = []
        low = (text or "").lower()
        for k in SKILL_DICT:
            if k.lower() in low:
                hits.append(k)
        # 额外：JD 里高频大写技术词兜底
        for tok in re.findall(r"[A-Za-z][A-Za-z0-9.+#]{2,}", text or ""):
            if tok not in hits and tok not in SKILL_DICT and tok.lower() not in low.split():
                pass
        return hits

    def tailor(self, job_id: int, resume_path: str | None = None, resume_text: str | None = None) -> dict:
        """按 JD 提取技能命中简历，输出定向优化草稿（命中/缺口/改写建议）。"""
        j = self.get_job(job_id)
        if not j:
            raise ValueError("岗位不存在: {}".format(job_id))
        if resume_text is None:
            p = resume_path or os.path.join(home(), "resume.txt")
            resume_text = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
        jd_skills = self.extract_skills(j.get("jd", "") or j.get("title", ""))
        resume_skills = self.extract_skills(resume_text)
        hit = [s for s in jd_skills if s in resume_skills]
        gap = [s for s in jd_skills if s not in resume_skills]
        lines = ["# 简历定向优化 · {} @ {}".format(j["title"], j["company"]), "",
                 "- 岗位ID: {}".format(job_id), "- 生成时间: {}".format(now()), "",
                 "## JD 命中（简历已覆盖，建议前置加粗量化）"]
        lines += ["- {} —— 在简历里补一条带数字的成就".format(s) for s in hit] or ["- （无命中）"]
        lines += ["", "## 技能缺口（JD 要求但简历没有，需补做项目或改述）"]
        lines += ["- {} —— 若已会，补案例；若不会，短期项目或转述相近技能".format(s) for s in gap] or ["- （无缺口）"]
        draft = "\n".join(lines)
        out = os.path.join(home(), "tailor_{}_{}.md".format(job_id, re.sub(r"\W+", "", j["company"])[:12]))
        with open(out, "w", encoding="utf-8") as f:
            f.write(draft)
        self._event(job_id, "tailor", "命中{}项/缺口{}项".format(len(hit), len(gap)))
        self.db.commit()
        return {"ok": True, "job_id": job_id, "hit": hit, "gap": gap,
                "draft": draft, "draft_path": out}

    # -------------------------------------------------- ③ question_bank
    def question_bank(self, job_id: int, resume_path=None, resume_text=None, limit_per_cat: int = 2) -> dict:
        j = self.get_job(job_id)
        if not j:
            raise ValueError("岗位不存在: {}".format(job_id))
        if resume_text is None:
            p = resume_path or os.path.join(home(), "resume.txt")
            resume_text = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
        skills = self.extract_skills(j.get("jd", "") or j.get("title", ""))[:5] or [j["title"]]
        role = j["title"] or "目标岗位"
        bank = {}
        for cat, tpls in _QUESTION_TEMPLATES.items():
            qs = []
            for t in tpls[:limit_per_cat]:
                fill = skills[0] if "{skill}" in t else ""
                qs.append(t.format(skill=fill, role=role))
            bank[cat] = qs
        # 针对每个命中技能各补一道技术题
        for s in skills[:3]:
            bank.setdefault("tech", []).insert(0, "你怎么向新人解释 {}，并给一个实战例子？".format(s))
        md = ["# 模拟面试题库 · {} @ {}".format(j["title"], j["company"]), "",
              "> 依据 JD + 简历自动生成，先自答一遍再约真人模拟。", ""]
        cn = {"tech": "技术", "project": "项目", "behavior": "行为", "role": "动机"}
        for cat, qs in bank.items():
            md.append("## {}题".format(cn.get(cat, cat)))
            md += ["- " + q for q in dict.fromkeys(qs)]
            md.append("")
        content = "\n".join(md)
        out = os.path.join(home(), "qbank_{}_{}.md".format(job_id, re.sub(r"\W+", "", j["company"])[:12]))
        with open(out, "w", encoding="utf-8") as f:
            f.write(content)
        self._event(job_id, "question_bank", "生成{}类{}题".format(len(bank), sum(len(v) for v in bank.values())))
        self.db.commit()
        return {"ok": True, "job_id": job_id, "skills": skills, "bank": bank,
                "markdown": content, "path": out}

    # -------------------------------------------------- ④ interview + review
    def log_interview(self, job_id: int, round_name: str = "1面", qa=None, blockers=None,
                      notes: str = "", date: str | None = None) -> dict:
        if not self.get_job(job_id):
            raise ValueError("岗位不存在: {}".format(job_id))
        qa = qa or []
        blockers = blockers or []
        self.db.execute(
            "INSERT INTO interviews(job_id,round,date,qa,blockers,notes,created_at) VALUES(?,?,?,?,?,?,?)",
            (job_id, round_name, date or now()[:10], json.dumps(qa, ensure_ascii=False),
             json.dumps(blockers, ensure_ascii=False), notes, now()))
        self._event(job_id, "interview:{}".format(round_name),
                    "{}问答/{}卡壳".format(len(qa), len(blockers)))
        # 进入面试阶段自动推进（若还在 applied）
        j = self.get_job(job_id)
        if j["status"] == "applied":
            self.advance(job_id, "interview", "记录{}后自动进入面试".format(round_name))
        self.db.commit()
        return {"ok": True, "job_id": job_id, "round": round_name,
                "qa": len(qa), "blockers": len(blockers)}

    def review(self, since_days: int = 0, to_file: bool = True) -> dict:
        """汇总面试问答与卡壳点，输出复盘结论（越面越有底）。since_days>0 只看近 N 天。"""
        sql = "SELECT * FROM interviews"
        args = []
        if since_days > 0:
            sql += " WHERE date >= ?"
            args = [(datetime.now() - timedelta(days=since_days)).strftime("%Y-%m-%d")]
        rows = self.db.execute(sql, args).fetchall()
        blocker_count = {}
        qa_total = 0
        by_job = {}
        for r in rows:
            job = self.get_job(r["job_id"]) or {}
            key = "{} @ {}".format(job.get("title", "?"), job.get("company", "?"))
            by_job.setdefault(key, {"rounds": 0, "blockers": []})
            by_job[key]["rounds"] += 1
            bks = json.loads(r["blockers"] or "[]")
            by_job[key]["blockers"] += bks
            for b in bks:
                blocker_count[b] = blocker_count.get(b, 0) + 1
            qa_total += len(json.loads(r["qa"] or "[]"))
        top_blockers = sorted(blocker_count.items(), key=lambda x: -x[1])[:8]
        md = ["# 求职复盘 · {}".format(now()[:10]), "",
              "- 面试记录: {} 场，累计问答 {} 条".format(len(rows), qa_total),
              "- 覆盖岗位: {} 个".format(len(by_job)), "",
              "## 高频卡壳点（优先攻克）"]
        md += ["- {}（{} 次）".format(b, c) for b, c in top_blockers] or ["- 暂无记录的卡壳点"]
        md += ["", "## 各岗位面试概况"]
        for k, v in by_job.items():
            md.append("- {}：{} 轮".format(k, v["rounds"]))
            if v["blockers"]:
                md.append("  - 卡壳：" + "；".join(dict.fromkeys(v["blockers"])))
        concl = self._review_conclusion(top_blockers, len(rows))
        md += ["", "## 结论与下一步", concl, ""]
        content = "\n".join(md)
        out = None
        if to_file:
            out = os.path.join(home(), "review_{}.md".format(now()[:10]))
            with open(out, "w", encoding="utf-8") as f:
                f.write(content)
        self.db.execute("INSERT INTO events(job_id,action,detail,created_at) VALUES(NULL,'review',?,?)",
                        ("复盘{}场".format(len(rows)), now()))
        self.db.commit()
        return {"ok": True, "interviews": len(rows), "top_blockers": top_blockers,
                "conclusion": concl, "markdown": content, "path": out}

    def _review_conclusion(self, top_blockers, n):
        if n == 0:
            return "尚未记录面试。先把在投岗位约起来，每面完一次用 `jp interview` 记问答与卡壳点。"
        if not top_blockers:
            return "已记录 {} 场面试但无卡壳点，建议复盘时明确记下面试中答得不好的问题。".format(n)
        focus = top_blockers[0][0]
        return "共 {} 场面试。最该补的是「{}」（{} 次卡壳）。建议：本周针对它做一次专项准备并模拟，" \
               "面完继续记录，让卡壳清单逐轮缩短。".format(n, focus, top_blockers[0][1])

    # -------------------------------------------------- stats / export / schedule
    def stats(self) -> dict:
        funnel = {s: self.db.execute("SELECT COUNT(*) c FROM jobs WHERE status=?", (s,)).fetchone()["c"] for s in STATUS}
        total = sum(funnel[s] for s in ["new", "applied", "interview", "offer", "rejected", "dropped"])
        active = funnel["new"] + funnel["applied"] + funnel["interview"]
        applied = funnel["applied"] + funnel["interview"] + funnel["offer"] + funnel["rejected"]
        interview = funnel["interview"] + funnel["offer"] + funnel["rejected"]
        return {"ok": True, "funnel": funnel, "total": total, "active": active,
                "interview_rate": round(interview / applied, 3) if applied else 0.0,
                "offer_rate": round(funnel["offer"] / applied, 3) if applied else 0.0}

    def export_markdown(self) -> str:
        rows = self.list_jobs()
        md = ["# 求职进度表", "",
              "| ID | 岗位 | 公司 | 状态 | 更新 |", "|---|---|---|---|---|"]
        for r in rows:
            md.append("| {} | {} | {} | {} | {} |".format(
                r["id"], r["title"], r["company"], r["status"], (r["updated_at"] or "")[:16]))
        content = "\n".join(md) + "\n"
        out = os.path.join(home(), "progress.md")
        with open(out, "w", encoding="utf-8") as f:
            f.write(content)
        return out

    def schedule(self, interval_days: int = 3, command: str | None = None) -> dict:
        """生成定时任务命令（发现新岗 + 复盘），对应文章「设置定时任务」。"""
        jp = "jp"
        disc = "{} discover --command {}".format(jp, command) if command else "# 需先配置 discover 来源命令"
        rev = "{} review".format(jp)
        daily = "0 */{} * * *  {}".format(interval_days, rev)
        return {
            "ok": True, "interval_days": interval_days,
            "linux_cron": ["{}  # 发现新岗位".format(disc), "{}  # 定期复盘".format(daily)],
            "windows_schtasks": [
                "schtasks /Create /SC DAILY /MO {} /TN JobPilot-Review /TR \"powershell -c '{}'\"".format(interval_days, rev),
                "schtasks /Create /SC DAILY /MO {} /TN JobPilot-Discover /TR \"powershell -c '{}'\"".format(interval_days, disc),
            ],
        }

    def close(self):
        self.db.close()


def open_tracker(path: str | None = None) -> Tracker:
    return Tracker(path)
