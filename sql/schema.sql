-- QuickAttendance local SQL schema (SQLite).
-- Initialized automatically by src/database/config.py into data/quickattendance.db.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS teacher (
  teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_name TEXT NOT NULL UNIQUE,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS students (
  student_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_name TEXT NOT NULL UNIQUE,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  name TEXT NOT NULL,
  face_embedding TEXT,
  voice_embedding TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS subjects (
  subject_id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_code TEXT NOT NULL,
  name TEXT NOT NULL DEFAULT 'Not Defined',
  section TEXT NOT NULL DEFAULT 'N/A',
  join_code TEXT NOT NULL UNIQUE,
  class_start_time TEXT NOT NULL DEFAULT '09:00',
  class_end_time TEXT NOT NULL DEFAULT '10:00',
  grace_minutes INTEGER NOT NULL DEFAULT 10 CHECK (grace_minutes >= 1),
  teacher_id INTEGER REFERENCES teacher(teacher_id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS subject_student (
  subject_id INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
  student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
  enrolled_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (subject_id, student_id)
);

CREATE TABLE IF NOT EXISTS attendance_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
  teacher_id INTEGER NOT NULL REFERENCES teacher(teacher_id) ON DELETE CASCADE,
  method TEXT NOT NULL CHECK (method IN ('manual', 'face', 'voice')),
  started_at TEXT NOT NULL DEFAULT (datetime('now')),
  ended_at TEXT
);

CREATE TABLE IF NOT EXISTS attendance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL REFERENCES attendance_sessions(id) ON DELETE CASCADE,
  timestamp TEXT NOT NULL DEFAULT (datetime('now')),
  subject_id INTEGER NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
  student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
  if_present INTEGER NOT NULL DEFAULT 0 CHECK (if_present IN (0, 1)),
  method TEXT NOT NULL CHECK (method IN ('manual', 'face', 'voice')),
  UNIQUE (session_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_subjects_teacher ON subjects(teacher_id);
CREATE INDEX IF NOT EXISTS idx_enrollment_student ON subject_student(student_id);
CREATE INDEX IF NOT EXISTS idx_attendance_student_time ON attendance(student_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_attendance_subject_time ON attendance(subject_id, timestamp DESC);
