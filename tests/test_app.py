import pytest
from werkzeug.security import generate_password_hash

from config import Config
from app import create_app
from app.database.db import get_db


@pytest.fixture
def app(tmp_path, monkeypatch):
    test_db = tmp_path / "test_hostelpass.db"
    monkeypatch.setattr(Config, "DATABASE", test_db)

    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def create_user(app, full_name="Test Student", matric="TEST001",
                email="test@example.com", password="Password123",
                role="student", is_active=1):
    with app.app_context():
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO users (
                full_name, matric_number, email,
                password_hash, role, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                full_name,
                matric,
                email,
                generate_password_hash(password),
                role,
                is_active
            )
        )
        db.commit()
        return cursor.lastrowid


def login_user(client, user_id, role="student"):
    with client.session_transaction() as session:
        session["user_id"] = user_id
        session["role"] = role


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json["app"] == "HostelPass"
    assert response.json["status"] == "success"


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "healthy"
    assert response.json["database"] == "initialized"


def test_login_page_loads(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_register_page_loads(client):
    response = client.get("/register")
    assert response.status_code == 200


def test_registration_creates_student_account(app, client):
    response = client.post("/register", data={
        "full_name": "Test Student",
        "matric_number": "test001",
        "email": "TEST@EXAMPLE.COM",
        "password": "Password123",
        "confirm_password": "Password123"
    })

    assert response.status_code == 302
    assert response.location.endswith("/welcome")

    with app.app_context():
        user = get_db().execute(
            "SELECT * FROM users WHERE matric_number = ?",
            ("TEST001",)
        ).fetchone()

        assert user is not None
        assert user["email"] == "test@example.com"
        assert user["role"] == "student"
        assert user["is_active"] == 1


def test_registration_rejects_duplicate_matric(app, client):
    create_user(app, matric="TEST001", email="first@example.com")

    response = client.post("/register", data={
        "full_name": "Another Student",
        "matric_number": "TEST001",
        "email": "second@example.com",
        "password": "Password123",
        "confirm_password": "Password123"
    })

    assert response.status_code == 200
    assert b"already registered" in response.data


def test_registration_rejects_duplicate_email(app, client):
    create_user(app, matric="TEST001", email="first@example.com")

    response = client.post("/register", data={
        "full_name": "Another Student",
        "matric_number": "TEST002",
        "email": "first@example.com",
        "password": "Password123",
        "confirm_password": "Password123"
    })

    assert response.status_code == 200
    assert b"already registered" in response.data


def test_registration_rejects_password_mismatch(client):
    response = client.post("/register", data={
        "full_name": "Test Student",
        "matric_number": "TEST001",
        "email": "test@example.com",
        "password": "Password123",
        "confirm_password": "WrongPassword"
    })

    assert response.status_code == 200
    assert b"Passwords do not match" in response.data


def test_login_with_valid_credentials(app, client):
    user_id = create_user(app)

    response = client.post("/login", data={
        "matric_number": "test001",
        "password": "Password123"
    })

    assert response.status_code == 302
    assert response.location.endswith("/welcome")

    with client.session_transaction() as session:
        assert session["user_id"] == user_id
        assert session["role"] == "student"


def test_login_rejects_wrong_password(app, client):
    create_user(app)

    response = client.post("/login", data={
        "matric_number": "TEST001",
        "password": "WrongPassword"
    })

    assert response.status_code == 200
    assert b"Invalid matric number or password" in response.data


def test_login_rejects_unknown_user(client):
    response = client.post("/login", data={
        "matric_number": "UNKNOWN",
        "password": "Password123"
    })

    assert response.status_code == 200
    assert b"Invalid matric number or password" in response.data


def test_login_rejects_disabled_account(app, client):
    create_user(app, is_active=0)

    response = client.post("/login", data={
        "matric_number": "TEST001",
        "password": "Password123"
    })

    assert response.status_code == 200
    assert b"This account has been disabled" in response.data

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_logout_clears_session(app, client):
    user_id = create_user(app)
    login_user(client, user_id)

    response = client.post("/logout")

    assert response.status_code == 302
    assert response.location.endswith("/login")

    with client.session_transaction() as session:
        assert "user_id" not in session
        assert "role" not in session


def test_welcome_requires_login(client):
    response = client.get("/welcome")

    assert response.status_code == 302
    assert response.location.endswith("/login")


def test_student_dashboard_requires_login(client):
    response = client.get("/student/dashboard")

    assert response.status_code == 302
    assert response.location.endswith("/login")


def test_porter_dashboard_requires_login(client):
    response = client.get("/porter/dashboard")

    assert response.status_code == 302
    assert response.location.endswith("/login")


def test_student_cannot_access_porter_dashboard(app, client):
    user_id = create_user(app, role="student")
    login_user(client, user_id, role="student")

    response = client.get("/porter/dashboard")

    assert response.status_code == 302
    assert response.location.endswith("/welcome")


def test_porter_cannot_access_student_dashboard(app, client):
    user_id = create_user(app, role="porter")
    login_user(client, user_id, role="porter")

    response = client.get("/student/dashboard")

    assert response.status_code == 302
    assert response.location.endswith("/welcome")