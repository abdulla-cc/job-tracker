"""Tests for BaseCV endpoints and CV tailoring logic.

Tests the /cv CRUD and /tailor-cv endpoint with mocked Groq calls.
"""

import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, create_engine, Session
from sqlmodel.pool import StaticPool

from main import app
from database import get_session
from dependencies import get_current_user
from models import BaseCV, User


# --- Fixtures ---

SAMPLE_CV = {
    "full_name": "Abdullah",
    "email": "abdullah@example.com",
    "phone": "+60123456789",
    "education": json.dumps([
        {"school": "Multimedia University", "degree": "BSc Computer Science (AI)", "dates": "2023-2027"}
    ]),
    "skills": json.dumps(["Python", "FastAPI", "SQL", "Docker", "Git"]),
    "experience": json.dumps([
        {
            "title": "Research Agent Developer",
            "company": "Personal Project",
            "bullets": [
                "Built a full RAG pipeline with FastAPI",
                "Deployed on Render with Docker",
            ],
        }
    ]),
    "projects": json.dumps([
        {
            "name": "Research Agent",
            "description": "Agentic RAG system",
            "bullets": ["arXiv API integration", "16 pytest tests"],
        }
    ]),
}

SAMPLE_JD = (
    "Senior Python Developer. Requirements: Python, FastAPI, SQL, Docker, "
    "3+ years experience. Nice to have: CI/CD, Kubernetes, Redis."
)


@pytest.fixture(name="client")
def client_fixture():
    """Create a test client with in-memory SQLite."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)

    def test_session():
        with Session(test_engine) as s:
            yield s

    def test_get_user():
        return User(id=1, email="test@example.com", hashed_password="x")

    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[get_current_user] = test_get_user

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


# --- /cv endpoint tests ---


class TestBaseCV:
    """Tests for POST /cv and GET /cv."""

    def test_save_cv_returns_201(self, client):
        resp = client.post("/cv", json=SAMPLE_CV)
        assert resp.status_code == 201
        data = resp.json()
        assert data["full_name"] == "Abdullah"
        assert data["email"] == "abdullah@example.com"
        assert "id" in data

    def test_get_cv_returns_200(self, client):
        client.post("/cv", json=SAMPLE_CV)
        resp = client.get("/cv")
        assert resp.status_code == 200
        assert resp.json()["full_name"] == "Abdullah"

    def test_get_cv_without_saving_returns_404(self, client):
        resp = client.get("/cv")
        assert resp.status_code == 404

    def test_save_cv_twice_upserts(self, client):
        """POST /cv twice should update, not create a second row."""
        resp1 = client.post("/cv", json=SAMPLE_CV)
        assert resp1.status_code == 201
        id1 = resp1.json()["id"]

        updated = {**SAMPLE_CV, "full_name": "Abdullah Updated"}
        resp2 = client.post("/cv", json=updated)
        assert resp2.status_code == 201
        assert resp2.json()["id"] == id1  # same ID
        assert resp2.json()["full_name"] == "Abdullah Updated"

    def test_cv_requires_auth(self, client):
        app.dependency_overrides.clear()
        resp = client.post("/cv", json=SAMPLE_CV)
        assert resp.status_code == 401

    def test_get_cv_requires_auth(self, client):
        app.dependency_overrides.clear()
        resp = client.get("/cv")
        assert resp.status_code == 401


# --- /tailor-cv endpoint tests ---


class TestTailorCV:
    """Tests for POST /tailor-cv with mocked Groq."""

    def _mock_groq_response(self, content: str) -> MagicMock:
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = content
        return mock_response

    def test_tailor_without_cv_returns_400(self, client):
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        assert resp.status_code == 400
        assert "Save your CV" in resp.json()["detail"]

    @patch("ai_service.client")
    def test_tailor_success(self, mock_client, client):
        tailored = json.dumps({
            "summary": "Python developer with FastAPI experience, applying for senior role.",
            "skills": ["FastAPI", "Python", "SQL", "Docker", "Git"],
            "experience": [
                {
                    "title": "Research Agent Developer",
                    "company": "Personal Project",
                    "bullets": [
                        "Designed and built RESTful APIs using FastAPI with authentication",
                        "Containerized application with Docker and deployed to cloud",
                    ],
                }
            ],
            "projects": [
                {
                    "name": "Research Agent",
                    "description": "Agentic RAG system",
                    "bullets": ["Built production FastAPI service", "Implemented 16 automated tests"],
                }
            ],
        })
        mock_client.chat.completions.create.return_value = self._mock_groq_response(tailored)

        # Save CV first
        client.post("/cv", json=SAMPLE_CV)

        # Then tailor
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "skills" in data
        assert "experience" in data
        assert "projects" in data
        assert isinstance(data["skills"], list)
        assert isinstance(data["experience"], list)

    @patch("ai_service.client")
    def test_tailor_reorders_skills(self, mock_client, client):
        """Skills relevant to the JD should come first."""
        tailored = json.dumps({
            "summary": "Match.",
            "skills": ["FastAPI", "Python", "SQL", "Docker", "Git"],
            "experience": [{"title": "Dev", "company": "Co", "bullets": ["Did stuff"]}],
            "projects": [{"name": "P", "description": "D", "bullets": ["B"]}],
        })
        mock_client.chat.completions.create.return_value = self._mock_groq_response(tailored)

        client.post("/cv", json=SAMPLE_CV)
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        skills = resp.json()["skills"]
        # FastAPI and Python should be first for a Python/FastAPI role
        assert skills[0] in ["FastAPI", "Python"]

    @patch("ai_service.client")
    def test_tailor_groq_error_returns_503(self, mock_client, client):
        mock_client.chat.completions.create.side_effect = Exception("Rate limited")

        client.post("/cv", json=SAMPLE_CV)
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        assert resp.status_code == 503

    @patch("ai_service.client")
    def test_tailor_malformed_response_returns_422(self, mock_client, client):
        mock_client.chat.completions.create.return_value = self._mock_groq_response(
            "Here is the tailored CV: {not valid json"
        )

        client.post("/cv", json=SAMPLE_CV)
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        assert resp.status_code == 422

    def test_tailor_requires_auth(self, client):
        app.dependency_overrides.clear()
        resp = client.post("/tailor-cv", json={"job_description": SAMPLE_JD})
        assert resp.status_code == 401


class TestAnalyzeEndpoint:
    """POST /analyze scores the JD against the *logged-in user's* saved CV."""

    VALID_ANALYSIS = json.dumps({
        "requirements": ["Python"],
        "nice_to_haves": ["Kubernetes"],
        "fit_score": 70,
        "fit_reasoning": "Good Python match.",
        "emphasize": ["FastAPI work"],
    })

    def _mock_groq_response(self, content: str) -> MagicMock:
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = content
        return mock_response

    def _sent_user_message(self, mock_client) -> str:
        messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
        return next(m["content"] for m in messages if m["role"] == "user")

    def test_analyze_without_cv_returns_400(self, client):
        response = client.post("/analyze", json={"job_description": SAMPLE_JD})
        assert response.status_code == 400
        assert "CV" in response.json()["detail"]

    @patch("ai_service.client")
    def test_analyze_uses_the_users_saved_cv(self, mock_client, client):
        distinctive_cv = {**SAMPLE_CV, "skills": json.dumps(["Elixir", "Phoenix"])}
        client.post("/cv", json=distinctive_cv)
        mock_client.chat.completions.create.return_value = self._mock_groq_response(
            self.VALID_ANALYSIS
        )

        response = client.post("/analyze", json={"job_description": SAMPLE_JD})

        assert response.status_code == 200
        assert response.json()["fit_score"] == 70
        sent = self._sent_user_message(mock_client)
        assert "Elixir" in sent and "Phoenix" in sent
        assert SAMPLE_JD in sent

    @patch("ai_service.client")
    def test_analyze_groq_error_returns_503(self, mock_client, client):
        client.post("/cv", json=SAMPLE_CV)
        mock_client.chat.completions.create.side_effect = Exception("rate limited")
        response = client.post("/analyze", json={"job_description": SAMPLE_JD})
        assert response.status_code == 503
        assert "rate limited" not in response.text  # internal error not leaked

    @patch("ai_service.client")
    def test_analyze_malformed_ai_output_returns_422(self, mock_client, client):
        client.post("/cv", json=SAMPLE_CV)
        mock_client.chat.completions.create.return_value = self._mock_groq_response("nope")
        response = client.post("/analyze", json={"job_description": SAMPLE_JD})
        assert response.status_code == 422


class TestCVShape:
    """CV sections are real JSON lists, validated when saved."""

    OBJECT_CV = {
        **{k: v for k, v in SAMPLE_CV.items() if k not in ("education", "skills", "experience", "projects")},
        "education": [{"school": "MMU", "degree": "BSc", "dates": "2023-2027"}],
        "skills": ["Python", "SQL"],
        "experience": [{"title": "Dev", "company": "Acme", "bullets": ["Built X"]}],
        "projects": [{"name": "P", "description": "d", "bullets": ["Did Y"]}],
    }

    def test_accepts_real_lists_and_returns_them(self, client):
        assert client.post("/cv", json=self.OBJECT_CV).status_code == 201
        data = client.get("/cv").json()
        assert data["skills"] == ["Python", "SQL"]
        assert data["experience"][0] == {"title": "Dev", "company": "Acme", "bullets": ["Built X"]}

    def test_still_accepts_json_strings_from_older_clients(self, client):
        assert client.post("/cv", json=SAMPLE_CV).status_code == 201  # SAMPLE_CV uses JSON strings
        assert client.get("/cv").json()["skills"] == ["Python", "FastAPI", "SQL", "Docker", "Git"]

    def test_blank_form_rows_are_allowed(self, client):
        blank = {**self.OBJECT_CV, "education": [{"school": "", "degree": "", "dates": ""}],
                 "experience": [{"title": "", "company": "", "bullets": [""]}]}
        assert client.post("/cv", json=blank).status_code == 201

    @pytest.mark.parametrize("field,bad", [
        ("skills", "not valid json"),
        ("skills", {"a": 1}),
        ("skills", [1, 2]),
        ("experience", [{"title": "Dev", "bullets": "not a list"}]),
        ("education", ["just a string"]),
        ("skills", ["x"] * 101),
        ("projects", [{"name": "P", "bullets": ["b"] * 31}]),
    ])
    def test_malformed_sections_are_rejected_with_422(self, client, field, bad):
        response = client.post("/cv", json={**self.OBJECT_CV, field: bad})
        assert response.status_code == 422
        assert client.get("/cv").status_code == 404  # nothing was stored

    def test_ai_gets_the_lists_directly(self, client):
        client.post("/cv", json=self.OBJECT_CV)
        with patch("ai_service.client") as mock_client:
            mock_client.chat.completions.create.return_value = MagicMock(
                choices=[MagicMock(message=MagicMock(content="nope"))]
            )
            client.post("/analyze", json={"job_description": SAMPLE_JD})
            prompt = mock_client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        assert '"skills": [\n    "Python"' in prompt
