-- Accélère l'affichage : index pour le tri/pagination et fonction légère pour les listes de filtres.
create index if not exists alerts_pub_id_idx on public.alerts (publication_date desc, id);
create index if not exists alerts_source_pub_idx on public.alerts (source_id, publication_date desc);

create or replace function public.get_filter_options() returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object(
    'countries', coalesce((select jsonb_agg(c order by c) from (select distinct country_published c from public_alerts where country_published is not null) t), '[]'::jsonb),
    'origins',   coalesce((select jsonb_agg(c order by c) from (select distinct country_origin c from public_alerts where country_origin is not null and btrim(country_origin) <> '') t), '[]'::jsonb)
  );
$$;
grant execute on function public.get_filter_options() to anon, authenticated;

analyze public.alerts;
