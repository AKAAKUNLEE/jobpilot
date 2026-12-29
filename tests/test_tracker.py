"""jobpilot 离线单元测试。"""
import json
import os

import pytest

from jobpilot import tracker as T


JD_PY = "负责服务端开发，要求 Python Go 分布式 高并发 Kubernetes Docker 微服务"
JD_AI = "大模型 NLP PyTorch 推荐系统 数据处理，加分项 Transformer"
RESUME = "3 年 Python 后端，熟悉 MySQL Redis，做过 Docker 部署，了解 K8s，沟通协作良好。"


@pytest.fixture
def tr(tmp_path, monkeypatch):
    db = str(tmp_path / "t.db")
    monkeypatch.setenv("JOBPILOT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("JOBPILOT_DB", db)
    t = T.Tracker(db)
    yield t
    t.close()


def test_add_and_dedup(tr):
    r1 = tr.add_job("后端", "腾讯", jd=JD_PY)
    r2 = tr.add_job("后端", "腾讯", jd=JD_PY)
    assert r2.get("deduped") is True
    assert r1["id"] == r2["id"]


def test_add_requires_fields(tr):
    with pytest.raises(ValueError):
        tr.add_job("", "")


def test_discover(tr):
    res = tr.discover(jobs=[{"title": "A", "company": "X", "jd": JD_PY},
                            {"title": "B", "company": "Y", "jd": JD_AI}])
    assert res["added"] == 2 and res["deduped"] == 0
    again = tr.discover(jobs=[{"title": "A", "company": "X"}])
    assert again["added"] == 0 and again["deduped"] == 1


def test_status_flow_legal_and_illegal(tr):
    j = tr.add_job("后端", "腾讯", jd=JD_PY)
    tr.advance(j["id"], "applied")
    tr.advance(j["id"], "interview")
    tr.advance(j["id"], "offer")
    with pytest.raises(ValueError):
        bad = tr.add_job("算法", "字节", jd=JD_AI)
        tr.advance(bad["id"], "offer")   # new → offer 非法


def test_tailor_hit_and_gap(tr):
    j = tr.add_job("后端", "腾讯", jd=JD_PY)
    r = tr.tailor(j["id"], resume_text=RESUME)
    assert "Python" in r["hit"] and "Docker" in r["hit"]
    assert "Go" in r["gap"] and "高并发" in r["gap"]
    assert os.path.isfile(r["draft_path"])


def test_question_bank(tr):
    j = tr.add_job("后端", "腾讯", jd=JD_PY)
    r = tr.question_bank(j["id"], resume_text=RESUME)
    assert set(r["bank"].keys()) == {"tech", "project", "behavior", "role"}
    assert any("Python" in q for q in r["bank"]["tech"])
    assert os.path.isfile(r["path"])


def test_interview_auto_advances(tr):
    j = tr.add_job("后端", "腾讯", jd=JD_PY)
    tr.advance(j["id"], "applied")
    tr.log_interview(j["id"], "1面", qa=["自我介绍"], blockers=["分布式一致性讲不清"])
    assert tr.get_job(j["id"])["status"] == "interview"


def test_review_aggregates_blockers(tr):
    a = tr.add_job("后端", "腾讯", jd=JD_PY)
    tr.advance(a["id"], "applied")
    tr.log_interview(a["id"], "1面", blockers=["分布式一致性讲不清", "K8s网络"])
    tr.log_interview(a["id"], "2面", blockers=["分布式一致性讲不清"])
    rv = tr.review()
    assert rv["top_blockers"][0][0] == "分布式一致性讲不清"
    assert rv["top_blockers"][0][1] == 2
    assert "分布式一致性讲不清" in rv["conclusion"]
    assert os.path.isfile(rv["path"])


def test_stats_funnel(tr):
    tr.add_job("A", "X")
    b = tr.add_job("B", "Y")
    tr.advance(b["id"], "applied")
    s = tr.stats()
    assert s["funnel"]["new"] == 1 and s["funnel"]["applied"] == 1
    assert "interview_rate" in s and "offer_rate" in s


def test_schedule_and_export(tr):
    sc = tr.schedule(interval_days=3, command="fetch-jobs")
    assert any("fetch-jobs" in c for c in sc["linux_cron"])
    assert len(sc["windows_schtasks"]) == 2
    tr.add_job("A", "X")
    p = tr.export_markdown()
    assert os.path.isfile(p) and "求职进度表" in open(p, encoding="utf-8").read()
