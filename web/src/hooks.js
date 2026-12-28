import { useEffect, useState } from 'react';

// Cache mémoire : un écran déjà visité s'affiche instantanément, puis se rafraîchit en arrière-plan.
const cache = new Map();

/**
 * useAsync(fn, deps, { key, keepPrevious })
 *  - key : clé de cache (affichage immédiat des dernières données connues)
 *  - keepPrevious : garde les données précédentes à l'écran pendant le chargement (listes filtrées)
 * Renvoie { data, loading (rien à afficher), refreshing (données affichées en cours de mise à jour), error }.
 */
export function useAsync(fn, deps, { key, keepPrevious = false } = {}) {
  const [s, setS] = useState(() => {
    const hit = key ? cache.get(key) : undefined;
    return { data: hit ?? null, loading: hit === undefined, refreshing: false, error: null };
  });
  useEffect(() => {
    let ok = true;
    const hit = key ? cache.get(key) : undefined;
    setS((x) => {
      const shown = hit !== undefined ? hit : keepPrevious ? x.data : null;
      return { data: shown, loading: shown === null, refreshing: shown !== null, error: null };
    });
    fn().then((d) => {
      if (key) cache.set(key, d);
      if (ok) setS({ data: d, loading: false, refreshing: false, error: null });
    }).catch((e) => ok && setS((x) => ({ ...x, loading: false, refreshing: false, error: e.message || String(e) })));
    return () => { ok = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return s;
}
