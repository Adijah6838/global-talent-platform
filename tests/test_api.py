import os, uuid, pytest, requests

BASE = os.getenv("API_URL", "http://localhost:8000")

def rand_email(): return f"t{uuid.uuid4().hex[:8]}@test.com"

def register(email, role="CANDIDATE"):
    r = requests.post(f"{BASE}/api/auth/register", json={"email": email, "password": "pass12345", "role": role, "full_name": "T"})
    assert r.status_code == 200
    return r.json()["token"]

def h(t): return {"Authorization": f"Bearer {t}"}

def test_health():
    r = requests.get(f"{BASE}/health")
    assert r.status_code == 200
    assert r.json()["status"] == "UP"

def test_register_returns_token():
    r = requests.post(f"{BASE}/api/auth/register", json={"email": rand_email(), "password": "pass12345", "role": "CANDIDATE", "full_name": "T"})
    assert r.status_code == 200
    assert "token" in r.json()

def test_duplicate_email_rejected():
    e = rand_email()
    register(e)
    r = requests.post(f"{BASE}/api/auth/register", json={"email": e, "password": "pass12345", "role": "CANDIDATE", "full_name": "T"})
    assert r.status_code == 409

def test_candidate_cannot_create_job():
    t = register(rand_email(), "CANDIDATE")
    r = requests.post(f"{BASE}/api/jobs", json={"title": "X", "seniority": "MID"}, headers=h(t))
    assert r.status_code == 403

def test_recruiter_can_create_job():
    t = register(rand_email(), "RECRUITER")
    r = requests.post(f"{BASE}/api/jobs", json={"title": "X", "seniority": "MID", "skills": []}, headers=h(t))
    assert r.status_code == 200
    assert "job_id" in r.json()

def test_match_score_is_explainable():
    rt = register(rand_email(), "RECRUITER")
    ct = register(rand_email(), "CANDIDATE")
    requests.put(f"{BASE}/api/candidates/me", json={"years_experience": 5, "skills": [{"name": "python", "years": 5}]}, headers=h(ct))
    job = requests.post(f"{BASE}/api/jobs", json={"title": "Y", "seniority": "SENIOR", "required_years_experience": 3, "skills": [{"name": "python", "weight": 2.0}]}, headers=h(rt)).json()
    a = requests.post(f"{BASE}/api/applications", json={"job_id": job["job_id"]}, headers=h(ct))
    assert a.status_code == 200
    assert 0 <= a.json()["match_score"] <= 100

def test_duplicate_application_rejected():
    rt = register(rand_email(), "RECRUITER")
    ct = register(rand_email(), "CANDIDATE")
    requests.put(f"{BASE}/api/candidates/me", json={"years_experience": 3, "skills": []}, headers=h(ct))
    job = requests.post(f"{BASE}/api/jobs", json={"title": "Z", "seniority": "MID", "skills": []}, headers=h(rt)).json()
    requests.post(f"{BASE}/api/applications", json={"job_id": job["job_id"]}, headers=h(ct))
    dup = requests.post(f"{BASE}/api/applications", json={"job_id": job["job_id"]}, headers=h(ct))
    assert dup.status_code == 409

def test_invalid_stage_rejected():
    rt = register(rand_email(), "RECRUITER")
    ct = register(rand_email(), "CANDIDATE")
    requests.put(f"{BASE}/api/candidates/me", json={"years_experience": 3, "skills": []}, headers=h(ct))
    job = requests.post(f"{BASE}/api/jobs", json={"title": "W", "seniority": "MID", "skills": []}, headers=h(rt)).json()
    app = requests.post(f"{BASE}/api/applications", json={"job_id": job["job_id"]}, headers=h(ct)).json()
    app_id = app["application_id"]
    bad = requests.post(f"{BASE}/api/applications/{app_id}/stage", json={"stage": "INVALID"}, headers=h(rt))
    assert bad.status_code == 400

def test_analytics_requires_auth():
    r = requests.get(f"{BASE}/api/analytics/dashboard")
    assert r.status_code == 401
