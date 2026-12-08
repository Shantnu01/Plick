# Plick — AI Classroom Attendance System

**Plick** is an AI-powered classroom attendance web app built with **Streamlit** and **Supabase (`pgvector`)**, supporting FaceID login, classroom photo & voice attendance, and manual overrides.

---

## Use Cases
- **Schools & Colleges:** Teachers manage subjects across Day Orders (`1–6`), take attendance from classroom group photos or voice roll calls, and review attendance records.
- **Fast Biometric Check-in:** Students register once with their FaceID (`512D`) and Voice (`256D`), enroll in subjects via code/QR, and log in using FaceID or password.
- **Audit-Safe Attendance:** Prevents backdating or late tampering using a **5:00 AM – 4:00 AM (next day)** edit window enforced in both the UI and PostgreSQL.

---

## Features
- **Teacher Portal:**
  - Password login & registration (`bcrypt` + Pydantic v2 validation).
  - **Manage Subjects:** Create subjects by `class` & `section`, assign Day Order (`1–6`) + time slots, and share enrollment codes / QR codes (`segno`).
  - **Take Attendance:** Filter scheduled classes by Day Order, scan up to 5 classroom photos (**InsightFace `buffalo_sc` ONNX**) or voice audio up to 60s (**`sherpa-onnx` WeSpeaker**), adjust via `st.data_editor`, and bulk-save in one database call.
  - **Attendance Records:** View per-date, per-subject `Present / Total` summaries.
- **Student Portal:**
  - Register with class, section, FaceID photo, and Voice sample (max 10s).
  - Log in via **Password** or **FaceID** (`pgvector` cosine search).
  - Join subjects by code, view per-subject attendance percentages & history, and update Face/Voice biometrics.
- **Security & Performance:**
  - `pgvector` batch RPCs (`<=>` cosine distance) for constant **1-call** multi-face/multi-voice matching.
  - 30-minute session inactivity auto-logout, upload size/duration caps, sanitized UI errors, and `@st.cache_data(ttl=60)` query caching.

---

## Tech Stack
- **Frontend:** Streamlit
- **Database & Vector Search:** Supabase (PostgreSQL + `pgvector`)
- **AI Models (CPU / ONNX):** `insightface` (`buffalo_sc`, `512D`), `sherpa-onnx` (`wespeaker_en_voxceleb_resnet34`, `256D`), `onnxruntime`
- **Validation & Security:** Pydantic v2, `bcrypt`, `segno`, `soundfile`

---

## Database Schema (Supabase / PostgreSQL)

### Tables
1. **`teachers`** — `(teacher_id, username, password, name)`
2. **`students`** — `(student_id, username, password, name, class, section, subject_ids bigint[], face_embedding vector(512), voice_embedding vector(256))`
3. **`subjects`** — `(subject_id, code, name, class, section, teacher_id)`
4. **`subject_slots`** — `(slot_id, subject_id, day_order, time_slot)`
5. **`attendance`** — `(attendance_id, student_id, subject_id, teacher_id, attendance_date, hour, is_present, marked_at)` with `unique (student_id, subject_id, attendance_date, hour)`

### SQL Setup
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

-- FaceID login (1 face -> top-2 matches)
create or replace function match_student_face(query_embedding vector(512))
returns table (student_id bigint, username text, name text, distance float)
language sql as $$
  select student_id, username, name, (face_embedding <=> query_embedding)::float as distance
  from students
  where face_embedding is not null
  order by face_embedding <=> query_embedding
  limit 2;
$$;

-- Batch classroom face matching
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

-- Batch classroom voice matching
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

-- Server-side 5:00 AM -> 4:00 AM next day edit lock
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

## Project Structure
```text
├── app.py                              # Entry point + session timeout
├── requirements.txt
├── .streamlit/
│   ├── config.toml                     # Light theme config
│   └── secrets.toml                    # Supabase credentials (gitignored)
└── src/
    ├── schemas.py                      # Pydantic v2 input/DB models
    ├── auth/login.py                   # Bcrypt auth & validation
    ├── errors/handlers.py              # Safe error formatting
    ├── database/
    │   ├── config.py                   # Supabase client
    │   ├── db.py                       # Student & vector DB calls
    │   └── teacher_db.py               # Teacher, subject & attendance DB calls
    ├── pipelines/
    │   ├── face_pipeline.py            # InsightFace buffalo_sc ONNX
    │   └── voice_pipeline.py           # sherpa-onnx WeSpeaker ONNX
    ├── components/
    │   ├── header.py
    │   ├── footer.py
    │   ├── subject_card.py
    │   ├── dialog_enroll.py
    │   └── dialog_share_subject.py
    ├── screens/
    │   ├── home_screen.py
    │   ├── teacher_screen.py
    │   └── student_screen.py
    └── ui/base_layout.py               # Custom CSS & styling
```

---

## How to Run Locally

1. **Create & activate a virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   pip install onnxruntime opencv-python-headless insightface sherpa-onnx soundfile
   ```

3. **Configure `.streamlit/secrets.toml`:**
   ```toml
   SUPABASE_URL = "https://your-project.supabase.co"
   SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
   SUPABASE_SECRET_KEY = "sb_secret_..."
   SUPABASE_JWKS_URL = "https://your-project.supabase.co/auth/v1/.well-known/jwks.json"
   ```

4. **Start the app:**
   ```powershell
   streamlit run app.py
   ```
   *(The `buffalo_sc` and `wespeaker_en_voxceleb_resnet34.onnx` models download automatically on first use.)*
