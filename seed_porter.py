from getpass import getpass
from werkzeug.security import generate_password_hash
from app import create_app
from app.database.db import get_db

app = create_app()

with app.app_context():
    print("\nCreate HostelPass Porter Account\n")

    full_name = input("Porter full name: ").strip()
    matric_number = input("Porter login ID: ").strip().upper()
    email = input("Porter email: ").strip().lower()
    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")

    if not full_name or not matric_number or not email or not password:
        print("Error: All fields are required.")
        exit()

    if len(password) < 8:
        print("Error: Password must be at least 8 characters.")
        exit()

    if password != confirm_password:
        print("Error: Passwords do not match.")
        exit()

    db = get_db()

    existing = db.execute(
        "SELECT id FROM users WHERE matric_number = ? OR email = ?",
        (matric_number, email)
    ).fetchone()

    if existing:
        print("Error: This login ID or email already exists.")
        exit()

    password_hash = generate_password_hash(password)

    db.execute(
        """
        INSERT INTO users (full_name, matric_number, email, password_hash, role)
        VALUES (?, ?, ?, ?, 'porter')
        """,
        (full_name, matric_number, email, password_hash)
    )

    db.commit()

    print("\nPorter account created successfully.")