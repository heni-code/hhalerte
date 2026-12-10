-- GPA : schéma initial. À exécuter dans Supabase > SQL Editor (ou via la CLI Supabase).
create extension if not exists pg_trgm;
create extension if not exists pgcrypto;

-- ───────── Tables ─────────
create table public.sources (
  id text primary key,                         -- slug : 'cpsc', 'fda', 'safety_gate'...
  name text not null,
  country text,                                -- pays de l'autorité (code ISO-2 ou 'EU')
  website text,
  api_url text,
  source_type text not null check (source_type in ('api','file','rss','scraping')),
  active boolean not null default true,
  last_successful_collection timestamptz,
  collection_frequency interval not null default '6 hours',
  license_note text,
  limitations text                              -- limites de la source, affichées sur « Sources officielles »
);

create table public.alerts (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.sources(id),
  source_record_id text not null,
  canonical_alert_id uuid references public.alerts(id),   -- renseigné si doublon d'une autre alerte
  title_original text,
  title_fr text,
  product_name text,
  brand text,
  manufacturer text,
  model text,
  country_origin text,                         -- pays d'origine / concerné, si connu
  country_published text,                      -- pays/organisme ayant publié
  publication_date date,
  collection_date timestamptz not null default now(),
  sector text,
  risk_level text check (risk_level in ('high','medium','low')),
  risk_level_basis text,                       -- règle ayant produit le niveau (transparence)
  hazard_original text,
  hazard_fr text,
  description_original text,
  description_fr text,
  measure_type text,                           -- recall, withdrawal, ban, warning...
  measure_detail text,
  official_url text,
  image_url text,
  original_language text,
  raw_data jsonb not null,                     -- contenu brut reçu, jamais modifié
  content_hash text not null,
  translation_status text not null default 'pending' check (translation_status in ('pending','done','not_needed')),
  publication_status text not null default 'published' check (publication_status in ('published','unpublished')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (source_id, source_record_id)
);

create table public.alert_sources (
  id uuid primary key default gen_random_uuid(),
  alert_id uuid not null references public.alerts(id) on delete cascade,
  source_id text not null references public.sources(id),
  source_record_id text not null,
  official_url text,
  unique (alert_id, source_id)
);

-- Corrections manuelles : table séparée, les données d'origine ne sont jamais écrasées.
create table public.alert_overrides (
  alert_id uuid primary key references public.alerts(id) on delete cascade,
  title_fr text,
  hazard_fr text,
  description_fr text,
  sector text,
  risk_level text check (risk_level in ('high','medium','low')),
  publication_status text check (publication_status in ('published','unpublished')),
  edited_by uuid references auth.users(id),
  updated_at timestamptz not null default now()
);

create table public.collection_logs (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.sources(id),
  start_time timestamptz not null default now(),
  end_time timestamptz,
  status text not null default 'running' check (status in ('running','success','error')),
  records_found int default 0,
  records_inserted int default 0,
  records_updated int default 0,
  records_ignored int default 0,
  error_message text
);

create table public.admin_users (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null default 'admin'
);

-- ───────── Index ─────────
create index alerts_pubdate_idx on public.alerts (publication_date desc);
create index alerts_filters_idx on public.alerts (sector, risk_level, country_published);
create index alerts_title_trgm on public.alerts using gin (title_original gin_trgm_ops);
create index alerts_brand_trgm on public.alerts using gin (brand gin_trgm_ops);
create index alerts_product_trgm on public.alerts using gin (product_name gin_trgm_ops);
create index alerts_translation_idx on public.alerts (translation_status) where translation_status = 'pending';
create index logs_source_idx on public.collection_logs (source_id, start_time desc);

-- ───────── updated_at automatique ─────────
create function public.set_updated_at() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
create trigger alerts_updated before update on public.alerts
  for each row execute function public.set_updated_at();

-- ───────── Sécurité (RLS) ─────────
create function public.is_admin() returns boolean
language sql security definer set search_path = public stable as $$
  select exists (select 1 from public.admin_users where user_id = auth.uid());
$$;

alter table public.sources enable row level security;
alter table public.alerts enable row level security;
alter table public.alert_sources enable row level security;
alter table public.alert_overrides enable row level security;
alter table public.collection_logs enable row level security;
alter table public.admin_users enable row level security;

-- Le public ne lit AUCUNE table directement (raw_data inclus) : il passe par les vues ci-dessous.
create policy sources_public_read on public.sources for select using (true);
create policy sources_admin_write on public.sources for all using (public.is_admin()) with check (public.is_admin());
create policy alerts_admin_all on public.alerts for all using (public.is_admin()) with check (public.is_admin());
create policy alert_sources_admin_all on public.alert_sources for all using (public.is_admin()) with check (public.is_admin());
create policy overrides_admin_all on public.alert_overrides for all using (public.is_admin()) with check (public.is_admin());
create policy logs_admin_read on public.collection_logs for select using (public.is_admin());
create policy admin_users_self_read on public.admin_users for select using (user_id = auth.uid());
-- Le collecteur utilise la clé service_role (contourne RLS) : uniquement dans les secrets GitHub.

-- ───────── Vues publiques (valeur corrigée si elle existe, sinon automatique) ─────────
create view public.public_alerts as
select
  a.id, a.source_id, s.name as source_name, s.country as source_country, a.source_record_id,
  a.canonical_alert_id,
  a.title_original, coalesce(o.title_fr, a.title_fr) as title_fr,
  a.product_name, a.brand, a.manufacturer, a.model,
  a.country_origin, a.country_published, a.publication_date, a.collection_date,
  coalesce(o.sector, a.sector) as sector,
  coalesce(o.risk_level, a.risk_level) as risk_level,
  a.risk_level_basis,
  a.hazard_original, coalesce(o.hazard_fr, a.hazard_fr) as hazard_fr,
  a.description_original, coalesce(o.description_fr, a.description_fr) as description_fr,
  a.measure_type, a.measure_detail, a.official_url, a.image_url, a.original_language,
  a.translation_status
from public.alerts a
join public.sources s on s.id = a.source_id
left join public.alert_overrides o on o.alert_id = a.id
where coalesce(o.publication_status, a.publication_status) = 'published';

create view public.public_alert_sources as
select x.alert_id, x.source_id, s.name as source_name, x.source_record_id, x.official_url
from public.alert_sources x
join public.sources s on s.id = x.source_id
join public.public_alerts pa on pa.id = x.alert_id;

grant select on public.public_alerts, public.public_alert_sources to anon, authenticated;
