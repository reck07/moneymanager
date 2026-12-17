-- Money Tracker — Supabase schema
-- Run this once in Supabase Dashboard -> SQL Editor.
-- Safe to re-run.

create extension if not exists pgcrypto;

create table if not exists public.transactions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  date date not null,
  type text not null check (type in ('income', 'expense')),
  category text not null check (char_length(category) between 1 and 40),
  amount numeric(12, 2) not null check (amount > 0),
  note text check (note is null or char_length(note) <= 200),
  created_at timestamptz not null default now()
);

create index if not exists transactions_user_date_idx
  on public.transactions (user_id, date desc, created_at desc);

alter table public.transactions enable row level security;

-- Remove old policies so this script is safe to run repeatedly.
drop policy if exists "transactions_select_own" on public.transactions;
drop policy if exists "transactions_insert_own" on public.transactions;
drop policy if exists "transactions_update_own" on public.transactions;
drop policy if exists "transactions_delete_own" on public.transactions;

create policy "transactions_select_own"
  on public.transactions for select
  using (auth.uid() = user_id);

create policy "transactions_insert_own"
  on public.transactions for insert
  with check (auth.uid() = user_id);

create policy "transactions_update_own"
  on public.transactions for update
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create policy "transactions_delete_own"
  on public.transactions for delete
  using (auth.uid() = user_id);

-- Investments and other assets.
create table if not exists public.assets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  kind text not null check (kind in ('stock', 'mutual_fund', 'asset')),
  name text not null check (char_length(name) between 1 and 60),
  symbol text check (symbol is null or char_length(symbol) <= 20),
  units numeric(18, 6) not null check (units > 0),
  buy_price numeric(14, 2) not null check (buy_price >= 0),
  current_price numeric(14, 2) not null check (current_price >= 0),
  note text check (note is null or char_length(note) <= 200),
  created_at timestamptz not null default now()
);

create index if not exists assets_user_created_idx
  on public.assets (user_id, created_at desc);

alter table public.assets enable row level security;

drop policy if exists "assets_select_own" on public.assets;
drop policy if exists "assets_insert_own" on public.assets;
drop policy if exists "assets_update_own" on public.assets;
drop policy if exists "assets_delete_own" on public.assets;

create policy "assets_select_own"
  on public.assets for select
  using (auth.uid() = user_id);

create policy "assets_insert_own"
  on public.assets for insert
  with check (auth.uid() = user_id);

create policy "assets_update_own"
  on public.assets for update
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create policy "assets_delete_own"
  on public.assets for delete
  using (auth.uid() = user_id);

-- Verification output.
select
  schemaname,
  tablename,
  rowsecurity as rls_enabled
from pg_tables
where schemaname = 'public' and tablename in ('transactions', 'assets');
