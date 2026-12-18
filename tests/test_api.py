import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def mk_voter(c, name="Ana", email="ana@example.com"):
    return c.post("/voters", json={"name": name, "email": email})


def mk_cand(c, name="Carlos", party="Azul"):
    return c.post("/candidates", json={"name": name, "party": party})


# ---------- Votantes ----------
def test_voter_crud(client):
    r = mk_voter(client)
    assert r.status_code == 201
    v = r.json()
    assert v["has_voted"] is False

    assert client.get(f"/voters/{v['id']}").json()["email"] == "ana@example.com"
    assert client.get("/voters").json()["total"] == 1
    assert client.delete(f"/voters/{v['id']}").status_code == 204
    assert client.get(f"/voters/{v['id']}").status_code == 404


def test_voter_duplicate_email(client):
    mk_voter(client)
    assert mk_voter(client, name="Otra", email="ANA@example.com").status_code == 409


def test_voter_validation(client):
    assert client.post("/voters", json={"name": "  ", "email": "a@b.com"}).status_code == 422
    assert client.post("/voters", json={"name": "X", "email": "no-es-email"}).status_code == 422
    assert client.post("/voters", json={"email": "a@b.com"}).status_code == 422


def test_voter_filter_and_pagination(client):
    for i in range(5):
        mk_voter(client, name=f"Persona {i}", email=f"p{i}@x.com")
    r = client.get("/voters", params={"page": 2, "page_size": 2}).json()
    assert r["total"] == 5 and r["pages"] == 3 and len(r["items"]) == 2
    assert client.get("/voters", params={"name": "persona 3"}).json()["total"] == 1
    assert client.get("/voters", params={"has_voted": True}).json()["total"] == 0


# ---------- Candidatos ----------
def test_candidate_crud(client):
    r = mk_cand(client)
    assert r.status_code == 201
    c = r.json()
    assert c["votes"] == 0
    assert client.get(f"/candidates/{c['id']}").json()["party"] == "Azul"
    assert client.get("/candidates", params={"party": "azu"}).json()["total"] == 1
    assert client.delete(f"/candidates/{c['id']}").status_code == 204
    assert client.get(f"/candidates/{c['id']}").status_code == 404


def test_candidate_party_optional(client):
    r = client.post("/candidates", json={"name": "Independiente"})
    assert r.status_code == 201 and r.json()["party"] is None


# ---------- Voter != Candidate ----------
def test_voter_cannot_be_candidate_and_viceversa(client):
    mk_voter(client, name="Luis Ruiz", email="luis@x.com")
    assert mk_cand(client, name="luis ruiz").status_code == 409

    mk_cand(client, name="María Soto")
    assert mk_voter(client, name="MARÍA SOTO", email="m@x.com").status_code == 409


# ---------- Votos ----------
def test_cast_vote_updates_everything(client):
    v = mk_voter(client).json()
    c = mk_cand(client).json()

    r = client.post("/votes", json={"voter_id": v["id"], "candidate_id": c["id"]})
    assert r.status_code == 201

    assert client.get(f"/voters/{v['id']}").json()["has_voted"] is True
    assert client.get(f"/candidates/{c['id']}").json()["votes"] == 1
    assert len(client.get("/votes").json()) == 1


def test_cannot_vote_twice(client):
    v = mk_voter(client).json()
    c1 = mk_cand(client, name="A").json()
    c2 = mk_cand(client, name="B").json()
    assert client.post("/votes", json={"voter_id": v["id"], "candidate_id": c1["id"]}).status_code == 201
    assert client.post("/votes", json={"voter_id": v["id"], "candidate_id": c2["id"]}).status_code == 409
    assert client.get(f"/candidates/{c2['id']}").json()["votes"] == 0


def test_vote_invalid_ids(client):
    v = mk_voter(client).json()
    c = mk_cand(client).json()
    assert client.post("/votes", json={"voter_id": v["id"], "candidate_id": 999}).status_code == 404
    assert client.post("/votes", json={"voter_id": 999, "candidate_id": c["id"]}).status_code == 404
    assert client.post("/votes", json={"voter_id": 0, "candidate_id": c["id"]}).status_code == 422
    # el votante sigue sin haber votado tras los intentos fallidos
    assert client.get(f"/voters/{v['id']}").json()["has_voted"] is False


def test_cannot_delete_voter_or_candidate_with_votes(client):
    v = mk_voter(client).json()
    c = mk_cand(client).json()
    client.post("/votes", json={"voter_id": v["id"], "candidate_id": c["id"]})
    assert client.delete(f"/voters/{v['id']}").status_code == 409
    assert client.delete(f"/candidates/{c['id']}").status_code == 409


# ---------- Estadísticas ----------
def test_statistics(client):
    c1 = mk_cand(client, name="A", party="X").json()
    c2 = mk_cand(client, name="B", party="Y").json()
    voters = [mk_voter(client, name=f"V{i}", email=f"v{i}@x.com").json() for i in range(5)]

    for v, c in zip(voters[:3], [c1, c1, c2]):
        client.post("/votes", json={"voter_id": v["id"], "candidate_id": c["id"]})

    s = client.get("/votes/statistics").json()
    assert s["total_votes"] == 3
    assert s["total_voters_who_voted"] == 3
    assert s["total_registered_voters"] == 5
    assert s["participation_percentage"] == 60.0
    by_id = {x["candidate_id"]: x for x in s["candidates"]}
    assert by_id[c1["id"]]["votes"] == 2 and by_id[c1["id"]]["percentage"] == 66.67
    assert by_id[c2["id"]]["votes"] == 1 and by_id[c2["id"]]["percentage"] == 33.33
    assert s["candidates"][0]["candidate_id"] == c1["id"]  # ordenado por votos


def test_statistics_empty(client):
    s = client.get("/votes/statistics").json()
    assert s["total_votes"] == 0 and s["candidates"] == []


# ---------- Auth ----------
def test_auth_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    assert client.get("/voters").status_code == 401
    assert client.get("/voters", headers={"Authorization": "Bearer malo"}).status_code == 401
    assert client.post("/auth/login", json={"username": "admin", "password": "x"}).status_code == 401

    tok = client.post(
        "/auth/login",
        json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
    ).json()["access_token"]
    assert client.get("/voters", headers={"Authorization": f"Bearer {tok}"}).status_code == 200
