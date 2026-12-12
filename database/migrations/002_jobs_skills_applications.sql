CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recruiter_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    seniority VARCHAR(20) NOT NULL CHECK (seniority IN ('JUNIOR','MID','SENIOR','LEAD')),
    salary_min_cents BIGINT,
    salary_max_cents BIGINT,
    location VARCHAR(100),
    required_years_experience INT NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','CLOSED','PAUSED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE job_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_name VARCHAR(100) NOT NULL,
    weight NUMERIC(4,2) NOT NULL DEFAULT 1.0,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE(job_id, skill_name)
);

CREATE TABLE candidate_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    skill_name VARCHAR(100) NOT NULL,
    years_experience INT NOT NULL DEFAULT 0,
    UNIQUE(candidate_id, skill_name)
);

CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id UUID NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    pipeline_stage VARCHAR(20) NOT NULL DEFAULT 'APPLIED'
        CHECK (pipeline_stage IN ('APPLIED','SCREENING','INTERVIEW','OFFER','HIRED','REJECTED')),
    match_score NUMERIC(5,2),
    match_explanation JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(candidate_id, job_id)
);

CREATE INDEX idx_jobs_recruiter ON jobs(recruiter_id);
CREATE INDEX idx_job_skills_job ON job_skills(job_id);
CREATE INDEX idx_candidate_skills_cand ON candidate_skills(candidate_id);
CREATE INDEX idx_apps_job ON applications(job_id);
CREATE INDEX idx_apps_candidate ON applications(candidate_id);
CREATE INDEX idx_apps_stage ON applications(pipeline_stage);