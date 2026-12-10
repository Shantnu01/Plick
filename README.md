# Plick — AI Classroom Attendance System

**Plick** is a full-stack AI classroom attendance web app built with **Streamlit**, **Supabase (`pgvector`)**, **Redis (`RQ`)**, and lightweight **ONNX** models for face and voice recognition.

---

## Key Features
- **Teacher Portal:**
  - Create subjects by `class` and `section`, add Day Order (`1–6`) + time slots, and share join codes / QR codes (`segno`).
  - Take attendance via **Classroom Photos** (InsightFace `buffalo_sc` ONNX), **Voice Roll Call** (`sherpa-onnx` WeSpeaker), or **Manual Override** (`st.data_editor`).
  - View attendance records filtered by **Date**, **Class**, and **Section**.
  - **5:00 AM – 4:00 AM (next day)** edit lock enforced in both UI and PostgreSQL.
- **Student Portal:**
  - Register with class, section, FaceID photo (`512D`), and Voice clip (`256D`, max 10s).
  - Log in with **Password** or **FaceID**, join subjects via code or QR link (`?join=CODE`), view attendance %, and update biometrics.
- **Scale & Security:**
  - Redis **Sliding Window Rate Limiter** on login, registration, FaceID, and AI scans.
  - Redis **`RQ` Background Worker** for heavy AI tasks (with automatic direct fallback if Redis is not set).
  - Pydantic v2 input validation, `bcrypt` password hashing, 30-minute inactivity timeout, `@st.cache_data(ttl=60)` caching, and sanitized DB errors.

---

## Screenshots

| Teacher Take Attendance | Teacher Manage Subjects | Student Dashboard | Student Update Biometrics |
| :---: | :---: | :---: | :---: |
| ![Take Attendance](docs/screenshots/teacher_attendance.png) | ![Manage Subjects](docs/screenshots/teacher_subjects.png) | ![Student Dashboard](docs/screenshots/student_dashboard.png) | ![Student Biometrics](docs/screenshots/student_biometrics.png) |

---

## System Design & How Everything Connects

```mermaid
flowchart LR
    User["User Browser"] --> App["app.py (Router + 30m Timeout + ?join QR)"]
    App --> Home["home_screen.py"]
    App --> Teacher["teacher_screen.py"]
    App --> Student["student_screen.py"]

    Teacher --> Auth["auth/login.py (Pydantic + bcrypt)"]
    Student --> Auth
    Auth --> RL["utils/rate_limit.py (Redis Sliding Window)"]
    Teacher --> RL
    Student --> RL

    Teacher --> Dialogs["components/ (dialogs + subject_card + header/footer)"]
    Student --> Dialogs

    Teacher --> Q["utils/queue.py (RQ Enqueue & Poll)"]
    Student --> Q
    Q --> Redis[("Upstash Redis")]
    Redis --> Worker["worker_tasks.py (RQ Worker)"]

    Worker --> FacePipe["pipelines/face_pipeline.py (InsightFace buffalo_sc 512D)"]
    Worker --> VoicePipe["pipelines/voice_pipeline.py (sherpa-onnx WeSpeaker 256D)"]

    Teacher --> TDB["database/teacher_db.py"]
    Student --> SDB["database/db.py"]
    Auth --> TDB
    Auth --> SDB
    FacePipe --> SDB
    VoicePipe --> TDB

    TDB --> Supa[("Supabase PostgreSQL + pgvector")]
    SDB --> Supa
```

---

## Database Schema (Supabase / PostgreSQL)

### Tables
1. **`teachers`**: `(teacher_id, username, password, name)`
2. **`students`**: `(student_id, username, password, name, class, section, subject_ids bigint[], face_embedding vector(512), voice_embedding vector(256))`
3. **`subjects`**: `(subject_id, code, name, class, section, teacher_id)`
4. **`subject_slots`**: `(slot_id, subject_id, day_order, time_slot)`
5. **`attendance`**: `(attendance_id, student_id, subject_id, teacher_id, attendance_date, hour, is_present, marked_at)` with `unique (student_id, subject_id, attendance_date, hour)`

### Complete SQL Setup
Run this in your **Supabase SQL Editor**:

```sql
create extension if not exists vector;

create table if not exists public.teachers (
  teacher_id bigint generated always as identity primary key,
  username text not null unique,
  password text not null,
  name text not null
);

create table if not exists public.students (
  student_id bigint generated always as identity primary key,
  username text not null unique,
  password text not null,
  name text not null,
  class int,
  section text,
  subject_ids bigint[] default '{}'::bigint[],
  face_embedding vector(512),
  voice_embedding vector(256)
);

create table if not exists public.subjects (
  subject_id bigint generated always as identity primary key,
  code text not null,
  name text not null,
  class int,
  section text,
  teacher_id bigint references public.teachers(teacher_id) on delete cascade
);

create table if not exists public.subject_slots (
  slot_id bigint generated always as identity primary key,
  subject_id bigint references public.subjects(subject_id) on delete cascade,
  day_order int not null,
  time_slot text not null
);

create table if not exists public.attendance (
  attendance_id bigint generated always as identity primary key,
  student_id bigint references public.students(student_id) on delete cascade,
  subject_id bigint references public.subjects(subject_id) on delete cascade,
  teacher_id bigint references public.teachers(teacher_id) on delete set null,
  attendance_date date not null default current_date,
  hour int not null,
  is_present boolean not null default false,
  marked_at timestamptz default now(),
  constraint attendance_unique_slot unique (student_id, subject_id, attendance_date, hour)
);

-- Indexes for scale
create index if not exists idx_students_face_hnsw on public.students using hnsw (face_embedding vector_cosine_ops);
create index if not exists idx_students_voice_hnsw on public.students using hnsw (voice_embedding vector_cosine_ops);
create index if not exists idx_students_subject_ids_gin on public.students using gin (subject_ids);
create index if not exists idx_subjects_teacher on public.subjects (teacher_id);
create index if not exists idx_slots_day_order on public.subject_slots (day_order, subject_id);
create index if not exists idx_attendance_subject_date_hour on public.attendance (subject_id, attendance_date, hour);
create index if not exists idx_attendance_student on public.attendance (student_id, attendance_date);

-- RPC: Student FaceID login (1 face -> top-2)
create or replace function match_student_face(query_embedding vector(512))
returns table (student_id bigint, username text, name text, distance float)
language sql as $$
  select student_id, username, name, (face_embedding <=> query_embedding)::float as distance
  from students
  where face_embedding is not null
  order by face_embedding <=> query_embedding
  limit 2;
$$;

-- RPC: Batch classroom face scan
create or replace function match_class_faces(
  query_embeddings vector(512)[],
  target_class int,
  target_section text,
  target_subject_id bigint
)
returns table (face_index int, student_id bigint, name text, distance float)
language sql as $$
  select q.idx::int as face_index, m.student_id, m.name, m.distance
  from unnest(query_embeddings) with ordinality as q(emb, idx)
  cross join lateral (
    select s.student_id, s.name, (s.face_embedding <=> q.emb)::float as distance
    from students s
    where s.class = target_class
      and s.section = target_section
      and target_subject_id = any(s.subject_ids)
      and s.face_embedding is not null
    order by s.face_embedding <=> q.emb
    limit 2
  ) m;
$$;

-- RPC: Batch classroom voice scan
create or replace function match_class_voices(
  query_embeddings vector(256)[],
  target_class int,
  target_section text,
  target_subject_id bigint
)
returns table (seg_index int, student_id bigint, name text, distance float)
language sql as $$
  select q.idx::int as seg_index, m.student_id, m.name, m.distance
  from unnest(query_embeddings) with ordinality as q(emb, idx)
  cross join lateral (
    select s.student_id, s.name, (s.voice_embedding <=> q.emb)::float as distance
    from students s
    where s.class = target_class
      and s.section = target_section
      and target_subject_id = any(s.subject_ids)
      and s.voice_embedding is not null
    order by s.voice_embedding <=> q.emb
    limit 2
  ) m;
$$;

-- Trigger: 5:00 AM -> 4:00 AM next day edit lock
create or replace function check_attendance_window()
returns trigger language plpgsql as $$
declare
  win_start timestamptz := (new.attendance_date::timestamp + time '05:00') at time zone 'Asia/Kolkata';
  win_end   timestamptz := ((new.attendance_date + 1)::timestamp + time '04:00') at time zone 'Asia/Kolkata';
begin
  if now() < win_start or now() > win_end then
    raise exception 'Attendance locked outside 5:00 AM - 4:00 AM window';
  end if;
  return new;
end;
$$;

drop trigger if exists trg_attendance_window on attendance;
create trigger trg_attendance_window
before insert or update on attendance
for each row execute function check_attendance_window();
```

---

## Function & Module Reference

| File | Key Functions | Purpose & Where Used |
| :--- | :--- | :--- |
| `app.py` | `main`, `check_session_timeout` | Routes screens, reads `?join=` QR params, enforces 30m inactivity timeout |
| `src/schemas.py` | `LoginInput`, `TeacherRegisterInput`, `StudentRegisterInput`, `UserDBCreate` | Pydantic v2 validation for auth forms & DB inserts |
| `src/auth/login.py` | `register_teacher`, `login_teacher`, `register_student`, `login_student`, `hash_pass`, `verify_pass` | Auth, `bcrypt` hashing, and rate-limit checks (`teacher_screen.py`, `student_screen.py`) |
| `src/database/db.py` | `check_existence`, `create_student`, `save_student_embedding`, `save_student_voice_embedding`, `find_student_by_face`, `find_class_students`, `enroll_student_by_code`, `get_student_subjects`, `get_student_attendance` | Student CRUD, `pgvector` face search, and enrollment (`student_screen.py`, `face_pipeline.py`, `worker_tasks.py`) |
| `src/database/teacher_db.py` | `create_teacher`, `create_subject`, `add_subject_slot`, `get_teacher_subjects`, `get_teacher_slots_by_day`, `get_enrolled_students`, `find_class_students_by_voice`, `save_attendance_bulk`, `get_attendance_for_subject`, `get_attendance_records`, `get_subject_stats` | Teacher CRUD, Day Order slots, bulk attendance, and stats (`teacher_screen.py`, `voice_pipeline.py`) |
| `src/pipelines/face_pipeline.py` | `load_face_model`, `resize_image`, `get_face_embedding`, `match_face`, `predict_attendance` | InsightFace `buffalo_sc` ONNX 512D embeddings & threshold matching (`worker_tasks.py`) |
| `src/pipelines/voice_pipeline.py` | `load_voice_encoder`, `is_audio_valid`, `embed_samples`, `get_voice_embedding`, `split_speech_segments`, `process_bulk_audio` | `sherpa-onnx` WeSpeaker 256D embeddings & bulk speech chunking (`worker_tasks.py`) |
| `utils/rate_limit.py` | `get_redis_url`, `get_redis`, `allow_request` | Redis Sorted Set sliding-window rate limiter (`login.py`, `teacher_screen.py`, `student_screen.py`) |
| `utils/queue.py` | `get_queue`, `enqueue_job`, `get_job_status` | Enqueues & polls `RQ` background jobs (`teacher_screen.py`, `student_screen.py`) |
| `worker_tasks.py` | `run_face_scan_job`, `run_voice_scan_job`, `run_faceid_login_job`, `run_face_embed_job`, `run_voice_embed_job`, `run_student_biometrics_job` | Pure-Python worker jobs executed by `rq worker` |
| `src/errors/handlers.py` | `format_validation_error`, `handle_db_error` | Cleans Pydantic errors & hides raw Postgres errors from UI |

---

## How to Set Up & Run (Simple Steps)

1. **Clone the repo & create a virtual environment:**
   ```powershell
   git clone https://github.com/Shantnu01/Plick.git
   cd Plick
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install packages:**
   ```powershell
   pip install -r requirements.txt
   pip install onnxruntime opencv-python-headless insightface sherpa-onnx soundfile redis rq
   ```

3. **Set up Supabase:**
   - Create a project on Supabase and run the **Complete SQL Setup** above in the SQL Editor.

4. **Add `.streamlit/secrets.toml`:**
   ```toml
   SUPABASE_URL = "https://your-project.supabase.co"
   SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
   SUPABASE_SECRET_KEY = "sb_secret_..."
   SUPABASE_JWKS_URL = "https://your-project.supabase.co/auth/v1/.well-known/jwks.json"
   APP_URL = "http://localhost:8501"

   # Optional (for Redis rate limiting & RQ background worker)
   UPSTASH_REDIS_REST_URL = "https://your-redis.upstash.io"
   UPSTASH_REDIS_REST_TOKEN = "your-token"
   ```

5. **Run the app:**
   ```powershell
   streamlit run app.py
   ```
   *(Optional)* If using Redis `RQ`, start the worker in a second terminal:
   ```powershell
   # Windows:
   .\venv\Scripts\rq.exe worker ai_jobs --url "rediss://default:YOUR_TOKEN@YOUR_HOST:6379" --worker-class rq.SimpleWorker

   # Linux / macOS:
   rq worker ai_jobs --url "rediss://default:YOUR_TOKEN@YOUR_HOST:6379"
   ```
