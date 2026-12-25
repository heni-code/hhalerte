import { useEffect, useState } from 'react';
export function useAsync(fn, deps) {
  const [s, setS] = useState({ loading: true, data: null, error: null });
  useEffect(() => {
    let ok = true;
    setS((x) => ({ ...x, loading: true, error: null }));
    fn().then((d) => ok && setS({ loading: false, data: d, error: null }))
        .catch((e) => ok && setS({ loading: false, data: null, error: e.message || String(e) }));
    return () => { ok = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return s;
}
