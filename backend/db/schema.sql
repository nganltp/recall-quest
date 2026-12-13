BEGIN;

CREATE TABLE subjects (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE CHECK (btrim(name) <> ''),
    description text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE topics (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject_id bigint NOT NULL REFERENCES subjects(id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    position integer NOT NULL DEFAULT 0 CHECK (position >= 0),
    UNIQUE (subject_id, name)
);
CREATE TABLE subtopics (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    topic_id bigint NOT NULL REFERENCES topics(id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    position integer NOT NULL DEFAULT 0 CHECK (position >= 0),
    UNIQUE (topic_id, name)
);
CREATE TABLE questions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subtopic_id bigint NOT NULL REFERENCES subtopics(id),
    content text NOT NULL CHECK (btrim(content) <> ''),
    type text NOT NULL CHECK (type IN ('single_choice', 'multiple_choice', 'true_false', 'short_answer')),
    options jsonb,
    correct_answer jsonb NOT NULL,
    explanation text,
    difficulty text NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy', 'medium', 'hard')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (options IS NULL OR jsonb_typeof(options) = 'array')
);
CREATE INDEX questions_subtopic_idx ON questions(subtopic_id);

CREATE TABLE users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username text NOT NULL UNIQUE CHECK (btrim(username) <> ''),
    display_name text,
    email text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_idx ON users(lower(email)) WHERE email IS NOT NULL;
CREATE TABLE practice_sessions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id bigint NOT NULL REFERENCES users(id),
    started_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    CHECK (completed_at IS NULL OR completed_at >= started_at)
);
CREATE INDEX practice_sessions_user_idx ON practice_sessions(user_id, started_at DESC);
CREATE TABLE answer_attempts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id bigint NOT NULL REFERENCES practice_sessions(id),
    question_id bigint NOT NULL REFERENCES questions(id),
    submitted_answer jsonb NOT NULL,
    is_correct boolean NOT NULL,
    answered_at timestamptz NOT NULL DEFAULT now(),
    duration_ms bigint CHECK (duration_ms >= 0),
    question_snapshot jsonb NOT NULL
);
CREATE INDEX answer_attempts_session_idx ON answer_attempts(session_id, answered_at);
CREATE INDEX answer_attempts_question_idx ON answer_attempts(question_id);

-- Preserve the question and marking key as they were when answered.
CREATE FUNCTION snapshot_attempt_question() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    SELECT jsonb_build_object(
        'content', q.content, 'type', q.type, 'options', q.options,
        'correct_answer', q.correct_answer, 'explanation', q.explanation,
        'difficulty', q.difficulty, 'subtopic_id', q.subtopic_id
    ) INTO NEW.question_snapshot FROM questions q WHERE q.id = NEW.question_id;
    RETURN NEW;
END;
$$;
CREATE TRIGGER snapshot_attempt_question
BEFORE INSERT ON answer_attempts
FOR EACH ROW EXECUTE FUNCTION snapshot_attempt_question();

COMMIT;
