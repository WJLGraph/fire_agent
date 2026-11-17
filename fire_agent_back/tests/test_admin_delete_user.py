"""管理员删除用户：个人数据清理回归（SQLite + 外键约束）。

生产事故：users 被 rag_history 等 5 张表外键引用且未设级联，删除用户直接 500。
这里用 SQLite 打开 PRAGMA foreign_keys 复现外键约束，验证接口先清理个人数据。
"""
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.routes import admin as admin_mod
from app.core.config import settings
from app.core.database import Base
from app.models.kb_document import KbChunk, KbDocument
from app.models.query_history import QueryHistory
from app.models.rag_history import RagHistory
from app.models.report import AnalysisReport
from app.models.task import AgentTask, AgentTaskStep
from app.models.user import User
from app.models.vision import VisionHistory

pytestmark = pytest.mark.asyncio


@pytest.fixture()
def db(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(conn, _record):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine, tables=[
        User.__table__,
        AgentTask.__table__,
        AgentTaskStep.__table__,
        AnalysisReport.__table__,
        QueryHistory.__table__,
        RagHistory.__table__,
        VisionHistory.__table__,
        KbDocument.__table__,
        KbChunk.__table__,
    ])
    session = sessionmaker(bind=engine)()
    # 偏好清理走 LangGraph PostgresStore，测试不连真库
    monkeypatch.setattr(settings, "PREFERENCES_ENABLED", False)
    yield session
    session.close()
    engine.dispose()


def _count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def _seed(db, tmp_path, task_status="completed"):
    admin = User(username="admin", password_hash="x", role="admin")
    target = User(username="to-delete", password_hash="x", role="user")
    keeper = User(username="keeper", password_hash="x", role="user")
    db.add_all([admin, target, keeper])
    db.commit()

    report = AnalysisReport(user_id=target.id, title="r", content="c")
    db.add(report)
    db.commit()
    task = AgentTask(user_id=target.id, user_query="q", status=task_status, report_id=report.id)
    db.add(task)
    db.commit()
    db.add(AgentTaskStep(task_id=task.id, step_name="s"))
    db.add_all([
        QueryHistory(user_id=target.id, query_text="q"),
        RagHistory(user_id=target.id, query_text="q"),
    ])
    image = tmp_path / "vision.png"
    image.write_bytes(b"x")
    db.add(VisionHistory(user_id=target.id, filename="vision.png", image_path=image.name))
    doc_file = tmp_path / "doc.md"
    doc_file.write_text("x", encoding="utf-8")
    doc = KbDocument(user_id=target.id, title="doc", source_path=str(doc_file))
    db.add(doc)
    db.commit()
    db.add(KbChunk(document_id=doc.id, content="chunk"))

    db.add(QueryHistory(user_id=keeper.id, query_text="keep"))
    db.commit()
    return admin, target, keeper, doc_file


async def test_delete_user_purges_personal_data(db, tmp_path, monkeypatch):
    monkeypatch.setattr(admin_mod, "VISION_UPLOAD_DIR", str(tmp_path))
    admin, target, keeper, doc_file = _seed(db, tmp_path)
    keeper_id = keeper.id

    res = await admin_mod.delete_user(target.id, current=admin, db=db)

    assert res["code"] == 200
    assert db.get(User, target.id) is None
    assert db.get(User, keeper_id) is not None
    for model in (AgentTask, AgentTaskStep, AnalysisReport, RagHistory,
                  VisionHistory, KbDocument, KbChunk):
        assert _count(db, model) == 0, model.__name__
    # 只保留未删除账号自己的查询历史
    assert _count(db, QueryHistory) == 1
    assert not (tmp_path / "vision.png").exists()
    assert not doc_file.exists()


async def test_delete_user_rejects_active_task(db, tmp_path):
    admin, target, *_ = _seed(db, tmp_path, task_status="running")

    with pytest.raises(HTTPException) as err:
        await admin_mod.delete_user(target.id, current=admin, db=db)

    assert err.value.status_code == 400
    assert db.get(User, target.id) is not None
