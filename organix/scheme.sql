CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL CHECK (LENGTH(username) BETWEEN 2 AND 40),
    username_key TEXT NOT NULL UNIQUE,
    email TEXT CHECK (LENGTH(email) <= 254),
    email_key TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '' CHECK (LENGTH(name) <= 100),
    bio TEXT NOT NULL DEFAULT '' CHECK (LENGTH(bio) <= 2000),
    qualifications TEXT NOT NULL DEFAULT '' CHECK (LENGTH(qualifications) <= 1000),
    avatar TEXT NOT NULL DEFAULT 'purple'
            CHECK (avatar IN ('purple', 'blue', 'green', 'orange', 'pink', 'slate')),
    created_at UTC_DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((email IS NULL) = (email_key IS NULL))
);


CREATE TABLE IF NOT EXISTS user_sessions (
    token_hash BLOB NOT NULL PRIMARY KEY CHECK (LENGTH(token_hash) = 32),
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);


CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (LENGTH(title) BETWEEN 1 AND 120),
    description TEXT NOT NULL DEFAULT '' CHECK (LENGTH(description) <= 3000),
    created_at UTC_DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);


CREATE TABLE IF NOT EXISTS project_members (
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('admin', 'member')),
    joined_at UTC_DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (project_id, user_id)
);


CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    assignee_id INTEGER,
    title TEXT NOT NULL CHECK (LENGTH(title) BETWEEN 1 AND 150),
    description TEXT NOT NULL DEFAULT '' CHECK (LENGTH(description) <= 6000),
    tag TEXT NOT NULL DEFAULT '' CHECK (LENGTH(tag) <= 40),
    priority TEXT NOT NULL DEFAULT 'mid' CHECK (priority IN ('low', 'mid', 'high')),
    deadline ISO_DATE,
    status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo', 'in_progress', 'done')),
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
    created_at UTC_DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (project_id, assignee_id)
    REFERENCES project_members(project_id, user_id)
);


CREATE TRIGGER IF NOT EXISTS unassign_tasks_before_member_delete
BEFORE DELETE ON project_members
BEGIN
    UPDATE tasks
    SET assignee_id = NULL,
        revision = revision + 1,
        status = CASE WHEN status = 'in_progress' THEN 'todo' ELSE status END
    WHERE project_id = OLD.project_id AND assignee_id = OLD.user_id;
END;


CREATE TABLE IF NOT EXISTS project_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    uploader_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    filename TEXT NOT NULL CHECK (LENGTH(filename) BETWEEN 1 AND 180),
    content BLOB NOT NULL CHECK (LENGTH(content) BETWEEN 1 AND 10485760),
    size INTEGER GENERATED ALWAYS AS (LENGTH(content)) STORED,
    created_at UTC_DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);