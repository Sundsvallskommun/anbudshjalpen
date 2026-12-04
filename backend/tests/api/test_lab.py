"""Lab mode (decision 0010): your own company behind the gate, listed on the login page, and the purge."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from pydantic import SecretStr
from sqlalchemy import Connection, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from anbudsklar.api.security import SESSION_COOKIE
from anbudsklar.config import Settings
from anbudsklar.models import Company, MatchRecord, Notice, QuestionLog, User
from anbudsklar.services.dates import utcnow
from anbudsklar.services.insights import list_insights
from anbudsklar.services.lab import create_lab_company, purge_expired

from .factories import Demo, add_cpv_codes, seed_demo

CODE = "workshop-2026"


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(
        update={"access_code": SecretStr(CODE), "lab_enabled": True, "lab_retention_days": 30}
    )


@pytest.fixture(autouse=True)
async def through_the_gate(client: httpx.AsyncClient) -> None:
    assert (await client.post("/api/gate", json={"code": CODE})).status_code == 204


async def test_config_says_the_lab_is_on(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/config")).json()["lab_enabled"] is True


async def test_a_participant_creates_a_company_and_is_signed_in(
    client: httpx.AsyncClient, db_session: AsyncSession, demo: Demo
) -> None:
    response = await client.post("/api/lab/companies", json={"name": " Fiktiv Måleri AB "})

    assert response.status_code == 201, response.text
    assert response.headers["set-cookie"].startswith(f"{SESSION_COOKIE}=")
    body = response.json()
    user = body["user"]
    assert user["role"] == "foretagare"
    assert user["name"] == "Deltagare"
    assert user["company"]["name"] == "Fiktiv Måleri AB"
    assert user["lab"]["expires_at"]
    # The company has no identity beyond its name, and the profile is theirs to fill in.
    company = await db_session.get(Company, user["company"]["id"])
    assert company is not None and company.is_lab and not company.is_fictitious and company.org_number is None
    profile = await client.get("/api/profile")
    assert profile.status_code == 200 and profile.json()["description"] == ""
    scope = body["conversation_scope"]
    assert scope and (await client.get("/api/session")).json()["conversation_scope"] == scope
    continued = (await client.post("/api/lab/sessions", json={"company_id": str(company.id)})).json()
    assert continued["user"]["id"] == user["id"] and continued["conversation_scope"] != scope

    # The demo personas are untouched, and the company is now on the login page.
    assert [persona["key"] for persona in body["personas"]] == ["foretagare", "inkopare"]
    assert [item["name"] for item in body["lab_companies"]] == ["Fiktiv Måleri AB"]


async def test_the_login_page_lists_lab_companies_to_continue_as(
    client: httpx.AsyncClient, db_session: AsyncSession, demo: Demo
) -> None:
    now = utcnow()
    first = await create_lab_company(
        db_session, "Första bolaget", now=now - timedelta(hours=1), retention_days=30
    )
    await create_lab_company(db_session, "Andra bolaget", now=now, retention_days=30)
    await create_lab_company(db_session, "Utgånget bolag", now=now - timedelta(days=31), retention_days=30)
    await db_session.flush()

    listed = (await client.get("/api/session")).json()["lab_companies"]
    assert [item["name"] for item in listed] == ["Andra bolaget", "Första bolaget"]

    signed_in = await client.post("/api/lab/sessions", json={"company_id": str(first.company_id)})
    assert signed_in.status_code == 200, signed_in.text
    assert signed_in.json()["user"]["company"]["name"] == "Första bolaget"
    assert (await client.get("/api/profile")).status_code == 200
    # The seeded demo company is not a lab company, so it cannot be continued as this way.
    refused = await client.post("/api/lab/sessions", json={"company_id": str(demo.company.id)})
    assert refused.status_code == 404


async def test_only_the_description_and_its_classification_belong_to_a_lab_profile(
    client: httpx.AsyncClient, db_session: AsyncSession, demo: Demo
) -> None:
    await add_cpv_codes(db_session, {"45442100": "Målning"})
    await client.post("/api/lab/companies", json={"name": "Fiktiv Måleri AB"})
    allowed = {"description": "Vi målar fasader.", "cpv_codes": ["45442100"]}
    saved = await client.put("/api/profile", json=allowed)
    assert saved.status_code == 200 and saved.json()["cpv_codes"] == allowed["cpv_codes"]
    assert (
        await client.put("/api/profile", json={**allowed, "annual_turnover_sek": 300_000})
    ).status_code == 422
    denied = await client.post("/api/profile/chat", json={"message": "Vi har numera tolv anställda."})
    assert denied.status_code == 200
    assert (denied.json()["applied"], denied.json()["changes"]) == (False, [])
    assert "testföretaget" in denied.json()["reply"]
    changed = await client.post(
        "/api/profile/chat", json={"message": "Ändra beskrivningen till: Vi målar dörrar."}
    )
    assert changed.status_code == 200 and changed.json()["applied"] is True
    profile = (await client.get("/api/profile")).json()
    assert (profile["description"], profile["cpv_codes"]) == ("Vi målar dörrar.", ["45442100"])
    assert profile["employees"] is None and profile["annual_turnover_sek"] is None


@pytest.mark.parametrize("reason", ["expired", "closed"])
async def test_existing_lab_sessions_end_even_before_purge(
    client: httpx.AsyncClient, db_session: AsyncSession, settings: Settings, reason: str
) -> None:
    signed_in = await client.post("/api/lab/companies", json={"name": "Fiktivt testföretag"})
    company = await db_session.get(Company, signed_in.json()["user"]["company"]["id"])
    assert company is not None
    if reason == "expired":
        company.expires_at = utcnow() - timedelta(minutes=1)
        await db_session.flush()
    else:
        settings.lab_enabled = False
    assert (await client.get("/api/profile")).status_code == 401
    assert (await client.get("/api/session")).json()["user"] is None


@pytest.mark.parametrize("route", ["notice", "ask"])
async def test_stale_lab_sessions_contribute_counts_and_anonymous_visits_can_contribute_examples(
    client: httpx.AsyncClient, db_session: AsyncSession, demo: Demo, route: str
) -> None:
    created = (await client.post("/api/lab/companies", json={"name": "Fiktivt bolag"})).json()
    company = await db_session.get(Company, created["user"]["company"]["id"])
    assert company is not None
    company.expires_at = utcnow() - timedelta(minutes=1)
    await db_session.flush()

    async def ask(text: str) -> httpx.Response:
        if route == "notice":
            return await client.post(f"/api/notices/{demo.notice.id}/questions", json={"question": text})
        return await client.post("/api/ask", json={"question": text, "notice_id": str(demo.notice.id)})

    assert (await ask("Vilken försäkring krävs enligt underlaget för våra målare?")).status_code == 200
    assert (await client.post("/api/session/logout")).status_code == 204
    anonymous = "Vilka bilagor krävs enligt underlaget?"
    assert (await ask(anonymous)).status_code == 200
    [insight] = await list_insights(db_session, utcnow() + timedelta(days=100))
    assert insight.question_count == 2 and insight.sample_questions == [anonymous]
    rows = (await db_session.execute(select(QuestionLog.company_id, QuestionLog.question))).all()
    assert set(rows) == {(None, None), (None, anonymous)}


async def test_ordinary_persona_requires_a_fictitious_company(
    client: httpx.AsyncClient, db_session: AsyncSession, settings: Settings
) -> None:
    now = utcnow()
    await create_lab_company(db_session, "Äldsta företaget", now=now, retention_days=30)
    assert (await client.get("/api/session")).json()["personas"] == []
    assert (await client.post("/api/session/login", json={"persona": "foretagare"})).status_code == 404
    demo = await seed_demo(db_session)
    demo.company_user.created_at = now + timedelta(hours=1)
    demo.other_user.created_at = now + timedelta(hours=2)
    await db_session.flush()
    settings.lab_enabled = False
    session = (await client.post("/api/session/login", json={"persona": "foretagare"})).json()
    assert session["user"]["company"]["id"] == str(demo.company.id)
    assert session["lab_companies"] == []


async def test_expired_companies_are_purged_with_what_belongs_to_them(
    db_session: AsyncSession, demo: Demo
) -> None:
    now = utcnow()
    expired = await create_lab_company(
        db_session, "Gammalt bolag", now=now - timedelta(days=31), retention_days=30
    )
    fresh = await create_lab_company(db_session, "Nytt bolag", now=now, retention_days=30)
    assert expired.company_id is not None
    db_session.add(
        MatchRecord(
            company_id=expired.company_id,
            notice_id=demo.notice.id,
            fit="passar",
            prefilter_score=0.5,
            engine="heuristic",
            assessment_version="test",
            payload={},
        )
    )
    for owner, question in [
        (expired.company_id, "Utgånget?"),
        (fresh.company_id, "Aktivt?"),
        (demo.company.id, "Demofråga?"),
        (None, "Anonym fråga?"),
    ]:
        db_session.add(
            QuestionLog(
                notice_id=demo.notice.id,
                company_id=owner,
                question=question,
                found_in_document=False,
                suggested_formal_question=True,
            )
        )
    await db_session.flush()

    deleted = await purge_expired(db_session, now)

    assert deleted == 1
    assert await db_session.get(Company, expired.company_id) is None
    assert await db_session.get(User, expired.id) is None
    assert await db_session.scalar(select(func.count()).select_from(MatchRecord)) == 0
    assert await db_session.get(Company, fresh.company_id) is not None
    assert await db_session.get(Company, demo.company.id) is not None  # the seeded demo company stays
    assert await db_session.get(Notice, demo.notice.id) is not None

    [insight] = await list_insights(db_session, now + timedelta(days=100))
    assert insight.question_count == insight.not_in_document_count == insight.formal_question_suggestions == 4
    assert set(insight.sample_questions) == {"Aktivt?", "Demofråga?", "Anonym fråga?"}
    assert set(await db_session.scalars(select(QuestionLog.question))) == {None, *insight.sample_questions}


async def test_upgrading_old_lab_data_preserves_counts_and_match_preferences(
    db_session: AsyncSession, demo: Demo
) -> None:
    script = ScriptDirectory(Path(__file__).parents[2] / "alembic").get_revision("d6f4a8c219b7")
    assert script is not None
    migration = script.module

    def downgrade(conn: Connection) -> None:
        with Operations.context(MigrationContext.configure(conn)):
            migration.downgrade()

    def upgrade(conn: Connection) -> None:
        with Operations.context(MigrationContext.configure(conn)):
            migration.upgrade()

    conn = await db_session.connection()
    await conn.run_sync(downgrade)
    user = await create_lab_company(db_session, "Fiktiv snickare", now=utcnow(), retention_days=30)
    company = await db_session.get(Company, user.company_id)
    assert company is not None
    company.description = "Vi bygger möbler."
    company.annual_turnover_sek = 500_000
    demo.company.annual_turnover_sek = 123_000
    match = MatchRecord(
        company_id=company.id,
        notice_id=demo.notice.id,
        fit="passar",
        engine="heuristic",
        payload={"summary": "Tidigare labbuppgift"},
        dismissed=True,
        notified_at=utcnow(),
    )
    db_session.add(match)
    for owner, question in [(None, "Äldre fråga utan ägare?"), (demo.company.id, "Demoföretagets fråga?")]:
        db_session.add(QuestionLog(notice_id=demo.notice.id, company_id=owner, question=question))
    await db_session.flush()
    await conn.run_sync(upgrade)
    await db_session.refresh(company)
    await db_session.refresh(match)
    await db_session.refresh(demo.company)
    assert company.description == "Vi bygger möbler." and company.annual_turnover_sek is None
    assert demo.company.annual_turnover_sek == 123_000
    assert match.stale and match.dismissed and match.notified_at is not None
    assert match.payload["summary"] == ""
    assert set(await db_session.scalars(select(QuestionLog.question))) == {None, "Demoföretagets fråga?"}
    await conn.run_sync(downgrade)
    assert set(await db_session.scalars(select(QuestionLog.question))) == {"", "Demoföretagets fråga?"}


class TestLabOff:
    @pytest.fixture
    def settings(self, settings: Settings) -> Settings:
        return settings.model_copy(update={"lab_enabled": False})

    async def test_the_lab_is_not_offered_or_reachable(self, client: httpx.AsyncClient, demo: Demo) -> None:
        assert (await client.get("/api/config")).json()["lab_enabled"] is False
        assert (await client.get("/api/session")).json()["lab_companies"] == []
        created = await client.post("/api/lab/companies", json={"name": "Testbolag"})
        assert created.status_code == 404
        continued = await client.post("/api/lab/sessions", json={"company_id": str(demo.company.id)})
        assert continued.status_code == 404
