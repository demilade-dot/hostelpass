CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    matric_number TEXT UNIQUE,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student'
        CHECK(role IN ('student', 'porter')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS semesters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    academic_session TEXT NOT NULL,
    semester_name TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(end_date >= start_date)
);


CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_semester
ON semesters(is_active)
WHERE is_active = 1;


CREATE TABLE IF NOT EXISTS exit_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    semester_id INTEGER,
    exit_type TEXT NOT NULL
        CHECK(exit_type IN ('day', 'extended', 'emergency')),
    departure_date TEXT NOT NULL,
    expected_return_date TEXT,
    emergency_reason TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN (
            'pending',
            'approved',
            'rejected',
            'cancelled',
            'exit_taken',
            'returned'
        )),
    rejection_reason TEXT,
    submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    approved_at TEXT,
    approved_by INTEGER,
    departure_at TEXT,
    departure_recorded_by INTEGER,
    returned_at TEXT,
    return_recorded_by INTEGER,
    cancelled_at TEXT,

    FOREIGN KEY(student_id) REFERENCES users(id),
    FOREIGN KEY(semester_id) REFERENCES semesters(id),
    FOREIGN KEY(approved_by) REFERENCES users(id),
    FOREIGN KEY(departure_recorded_by) REFERENCES users(id),
    FOREIGN KEY(return_recorded_by) REFERENCES users(id)
);


CREATE TABLE IF NOT EXISTS guardian_signatures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exit_request_id INTEGER NOT NULL UNIQUE,
    guardian_name TEXT NOT NULL,
    relationship TEXT NOT NULL,
    signature_data TEXT NOT NULL,
    signed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    token_hash TEXT,
    token_expires_at TEXT,
    token_used INTEGER NOT NULL DEFAULT 0,

    FOREIGN KEY(exit_request_id) REFERENCES exit_requests(id)
);


CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_id INTEGER NOT NULL,
    exit_request_id INTEGER,
    type TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(recipient_id) REFERENCES users(id),
    FOREIGN KEY(exit_request_id) REFERENCES exit_requests(id)
);


CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER,
    exit_request_id INTEGER,
    action TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(actor_id) REFERENCES users(id),
    FOREIGN KEY(exit_request_id) REFERENCES exit_requests(id)
);


CREATE TABLE IF NOT EXISTS notification_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exit_request_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    triggered_date TEXT NOT NULL,

    UNIQUE(exit_request_id, event_type, triggered_date),
    FOREIGN KEY(exit_request_id) REFERENCES exit_requests(id)
);


CREATE INDEX IF NOT EXISTS idx_exit_student
ON exit_requests(student_id);

CREATE INDEX IF NOT EXISTS idx_exit_status
ON exit_requests(status);

CREATE INDEX IF NOT EXISTS idx_notifications_recipient
ON notifications(recipient_id, is_read);

CREATE INDEX IF NOT EXISTS idx_activity_created
ON activity_logs(created_at);