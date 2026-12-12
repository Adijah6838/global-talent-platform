from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
import os, uuid

app = FastAPI(title="Global Talent API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

DB = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/talent_dev")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-in-prod")
JWT_ALG = "HS256"
JWT_EXP_HOURS = 8

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)

def db():
    return psycopg.connect(DB, row_factory=dict_row)

def hash_password(p: str) -> str:
    return pwd.hash(p[:72])

def verify_password(p: str, h: str) -> bool:
    try:
        return pwd.verify(p[:72], h)
    except Exception:
        return False

def create_token(user_id: str, role: str) -> str:
    payload = {"sub": user_id, "role": role, "exp": datetime.utcnow() + timedelta(hours=JWT_EXP_HOURS)}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def current_user(creds: HTTPAuthorizationCredentials = Depends(security)):
    if creds is None:
        raise HTTPException(401, "missing bearer token")
    try:
        payload = jwt.decode(creds.credentials, JWT_SECRET, algorithms=[JWT_ALG])
        return {"user_id": payload["sub"], "role": payload["role"]}
    except JWTError:
        raise HTTPException(401, "invalid token")

def require_role(*roles):
    def checker(u = Depends(current_user)):
        if u["role"] not in roles:
            raise HTTPException(403, f"requires role: {roles}")
        return u
    return checker

@app.get("/health")
def health():
    try:
        with db() as c, c.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema='public'")
            return {"status": "UP", "service": "backend", "tables": cur.fetchone()["n"]}
    except Exception as e:
        return {"status": "DEGRADED", "error": str(e)}

class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    role: str
    full_name: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

@app.post("/api/auth/register")
def register(r: RegisterIn):
    if r.role not in ("CANDIDATE", "RECRUITER", "ADMIN"):
        raise HTTPException(400, "invalid role")
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM users WHERE email=%s", (r.email,))
        if cur.fetchone():
            raise HTTPException(409, "email exists")
        uid = str(uuid.uuid4())
        cur.execute("INSERT INTO users (id, email, password_hash, role, full_name) VALUES (%s,%s,%s,%s,%s)",
                    (uid, r.email, hash_password(r.password), r.role, r.full_name))
        if r.role == "CANDIDATE":
            cur.execute("INSERT INTO candidates (id, user_id) VALUES (%s,%s)", (str(uuid.uuid4()), uid))
        c.commit()
    return {"user_id": uid, "token": create_token(uid, r.role), "role": r.role}

@app.post("/api/auth/login")
def login(l: LoginIn):
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT id, password_hash, role FROM users WHERE email=%s", (l.email,))
        row = cur.fetchone()
    if not row or not verify_password(l.password, row["password_hash"]):
        raise HTTPException(401, "invalid credentials")
    return {"user_id": str(row["id"]), "token": create_token(str(row["id"]), row["role"]), "role": row["role"]}

class JobIn(BaseModel):
    title: str
    description: Optional[str] = None
    seniority: str
    location: Optional[str] = None
    required_years_experience: int = 0
    salary_min_cents: Optional[int] = None
    salary_max_cents: Optional[int] = None
    skills: List[dict] = []

@app.post("/api/jobs")
def create_job(j: JobIn, u = Depends(require_role("RECRUITER", "ADMIN"))):
    jid = str(uuid.uuid4())
    with db() as c, c.cursor() as cur:
        cur.execute("INSERT INTO jobs (id, recruiter_id, title, description, seniority, location, required_years_experience, salary_min_cents, salary_max_cents) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (jid, u["user_id"], j.title, j.description, j.seniority, j.location, j.required_years_experience, j.salary_min_cents, j.salary_max_cents))
        for s in j.skills:
            cur.execute("INSERT INTO job_skills (id, job_id, skill_name, weight, is_required) VALUES (%s,%s,%s,%s,%s)",
                        (str(uuid.uuid4()), jid, s["name"], s.get("weight", 1.0), s.get("required", True)))
        c.commit()
    return {"job_id": jid}

@app.get("/api/jobs")
def list_jobs():
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT id, title, seniority, location, required_years_experience, status FROM jobs WHERE status='OPEN' ORDER BY created_at DESC")
        return {"jobs": cur.fetchall()}

class CandUpdate(BaseModel):
    headline: Optional[str] = None
    years_experience: Optional[int] = None
    education: Optional[str] = None
    portfolio_url: Optional[str] = None
    skills: Optional[List[dict]] = None

@app.put("/api/candidates/me")
def update_me(c: CandUpdate, u = Depends(require_role("CANDIDATE"))):
    with db() as c_conn, c_conn.cursor() as cur:
        cur.execute("SELECT id FROM candidates WHERE user_id=%s", (u["user_id"],))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "candidate profile not found")
        cid = str(row["id"])
        cur.execute("UPDATE candidates SET headline=COALESCE(%s,headline), years_experience=COALESCE(%s,years_experience), education=COALESCE(%s,education), portfolio_url=COALESCE(%s,portfolio_url), updated_at=NOW() WHERE id=%s",
                    (c.headline, c.years_experience, c.education, c.portfolio_url, cid))
        if c.skills is not None:
            cur.execute("DELETE FROM candidate_skills WHERE candidate_id=%s", (cid,))
            for s in c.skills:
                cur.execute("INSERT INTO candidate_skills (id, candidate_id, skill_name, years_experience) VALUES (%s,%s,%s,%s)",
                            (str(uuid.uuid4()), cid, s["name"], s.get("years", 0)))
        c_conn.commit()
    return {"candidate_id": cid}

@app.post("/api/candidates/me/resume")
async def upload_resume(file: UploadFile = File(...), u = Depends(require_role("CANDIDATE"))):
    if not file.filename.lower().endswith(".txt"):
        raise HTTPException(400, "only .txt resumes supported")
    content = (await file.read()).decode("utf-8", errors="ignore")
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM candidates WHERE user_id=%s", (u["user_id"],))
        cid = str(cur.fetchone()["id"])
        cur.execute("UPDATE candidates SET resume_text=%s, resume_path=%s, updated_at=NOW() WHERE id=%s",
                    (content, file.filename, cid))
        c.commit()
    return {"candidate_id": cid, "resume_chars": len(content)}

def compute_match(candidate_id: str, job_id: str, weights_override: Optional[dict] = None):
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT years_experience, resume_text FROM candidates WHERE id=%s", (candidate_id,))
        cand = cur.fetchone()
        if not cand:
            raise HTTPException(404, "candidate not found")
        cur.execute("SELECT required_years_experience FROM jobs WHERE id=%s", (job_id,))
        job = cur.fetchone()
        if not job:
            raise HTTPException(404, "job not found")
        cur.execute("SELECT skill_name, weight, is_required FROM job_skills WHERE job_id=%s", (job_id,))
        req_skills = cur.fetchall()
        cur.execute("SELECT skill_name FROM candidate_skills WHERE candidate_id=%s", (candidate_id,))
        cand_skills = {r["skill_name"].lower() for r in cur.fetchall()}
        if cand["resume_text"]:
            for w in cand["resume_text"].lower().split():
                cand_skills.add(w.strip(".,;:").lower())

    w_skills = (weights_override or {}).get("skills", 0.6)
    w_exp = (weights_override or {}).get("experience", 0.4)

    total_weight = sum(float(s["weight"]) for s in req_skills) or 1.0
    matched = []
    missing = []
    skill_score = 0.0
    for s in req_skills:
        sname = s["skill_name"].lower()
        sw = float(s["weight"])
        if sname in cand_skills:
            skill_score += sw
            matched.append(s["skill_name"])
        else:
            missing.append(s["skill_name"])
    skill_pct = skill_score / total_weight if total_weight else 0.0

    cand_years = cand["years_experience"] or 0
    req_years = job["required_years_experience"] or 0
    if req_years == 0:
        exp_pct = 1.0
    elif cand_years >= req_years:
        exp_pct = 1.0
    else:
        exp_pct = cand_years / req_years

    final = round((skill_pct * w_skills + exp_pct * w_exp) * 100, 2)

    explanation = {
        "final_score": final,
        "skills_score_pct": round(skill_pct * 100, 2),
        "experience_score_pct": round(exp_pct * 100, 2),
        "weights_used": {"skills": w_skills, "experience": w_exp},
        "matched_skills": matched,
        "missing_skills": missing,
        "candidate_years": cand_years,
        "required_years": req_years,
    }
    return final, explanation

@app.post("/api/jobs/{job_id}/score/{candidate_id}")
def score_candidate(job_id: str, candidate_id: str, u = Depends(require_role("RECRUITER", "ADMIN"))):
    score, expl = compute_match(candidate_id, job_id)
    return {"job_id": job_id, "candidate_id": candidate_id, "match_score": score, "explanation": expl}

class ApplyIn(BaseModel):
    job_id: str

@app.post("/api/applications")
def apply(a: ApplyIn, u = Depends(require_role("CANDIDATE"))):
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM candidates WHERE user_id=%s", (u["user_id"],))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "candidate profile missing")
        cid = str(row["id"])
        cur.execute("SELECT id FROM applications WHERE candidate_id=%s AND job_id=%s", (cid, a.job_id))
        if cur.fetchone():
            raise HTTPException(409, "already applied")
        score, expl = compute_match(cid, a.job_id)
        aid = str(uuid.uuid4())
        cur.execute("INSERT INTO applications (id, candidate_id, job_id, match_score, match_explanation) VALUES (%s,%s,%s,%s,%s)", (aid, cid, a.job_id, score, Jsonb(expl)))
        c.commit()
    return {"application_id": aid, "match_score": score}

class StageIn(BaseModel):
    stage: str

@app.post("/api/applications/{app_id}/stage")
def move_stage(app_id: str, s: StageIn, u = Depends(require_role("RECRUITER", "ADMIN"))):
    valid = {"APPLIED","SCREENING","INTERVIEW","OFFER","HIRED","REJECTED"}
    if s.stage not in valid:
        raise HTTPException(400, "invalid stage")
    with db() as c, c.cursor() as cur:
        cur.execute("UPDATE applications SET pipeline_stage=%s, updated_at=NOW() WHERE id=%s", (s.stage, app_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "application not found")
        c.commit()
    return {"application_id": app_id, "stage": s.stage}

@app.get("/api/analytics/dashboard")
def dashboard(u = Depends(require_role("RECRUITER", "ADMIN"))):
    with db() as c, c.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM candidates"); total = cur.fetchone()["n"]
        cur.execute("SELECT pipeline_stage, COUNT(*) AS n FROM applications GROUP BY pipeline_stage")
        by_stage = {r["pipeline_stage"]: r["n"] for r in cur.fetchall()}
        cur.execute("SELECT COUNT(*) AS n FROM applications WHERE pipeline_stage='HIRED'"); hired = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM applications WHERE pipeline_stage='INTERVIEW'"); interviews = cur.fetchone()["n"]
        conv = round((hired / interviews * 100), 2) if interviews else 0
        cur.execute("SELECT AVG(EXTRACT(EPOCH FROM (updated_at - created_at))/3600) AS hrs FROM applications WHERE pipeline_stage='HIRED'")
        avg = cur.fetchone()["hrs"]
        cur.execute("SELECT COUNT(*) AS n FROM applications WHERE pipeline_stage='APPLIED'"); awaiting = cur.fetchone()["n"]
    return {"total_candidates": total, "awaiting_review": awaiting, "interview_conversion_rate_pct": conv, "avg_hiring_time_hours": round(float(avg), 2) if avg else None, "distribution": by_stage}