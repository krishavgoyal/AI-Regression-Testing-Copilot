create extension if not exists pgcrypto;

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email varchar(255) not null unique,
  full_name varchar(255),
  password_hash varchar(255) not null,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists test_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id) on delete cascade,
  target_url varchar(2048) not null,
  status varchar(32) not null default 'queued',
  auth_config jsonb,
  exclusions jsonb,
  priority_pages jsonb,
  totals jsonb not null default '{}'::jsonb,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

create index if not exists idx_test_runs_user_created on test_runs(user_id, created_at desc);
create index if not exists idx_test_runs_status on test_runs(status);

create table if not exists bugs (
  id uuid primary key default gen_random_uuid(),
  test_run_id uuid not null references test_runs(id) on delete cascade,
  severity varchar(32) not null,
  title varchar(255) not null,
  description text not null,
  expected_behavior text not null,
  actual_behavior text not null,
  steps_to_reproduce jsonb not null,
  recommendation text not null,
  evidence jsonb not null default '{}'::jsonb,
  jira_key varchar(64),
  created_at timestamptz not null default now()
);

create table if not exists reports (
  id uuid primary key default gen_random_uuid(),
  test_run_id uuid not null references test_runs(id) on delete cascade,
  report_type varchar(16) not null,
  path varchar(2048) not null,
  content bytea,
  created_at timestamptz not null default now()
);

create table if not exists screenshots (
  id uuid primary key default gen_random_uuid(),
  test_run_id uuid not null references test_runs(id) on delete cascade,
  url varchar(2048) not null,
  path varchar(2048) not null,
  content bytea,
  diff_score integer,
  created_at timestamptz not null default now()
);

create table if not exists site_maps (
  id uuid primary key default gen_random_uuid(),
  test_run_id uuid not null references test_runs(id) on delete cascade,
  url varchar(2048) not null,
  parent_url varchar(2048),
  depth integer not null,
  metadata_json jsonb not null default '{}'::jsonb
);
