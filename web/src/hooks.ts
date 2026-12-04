import { useEffect, useState, type DependencyList } from 'react';

export function useLoad<T>(load: () => Promise<T>, dependencies: DependencyList) {
  const [state, setState] = useState<{ data?: T; error?: unknown; loading: boolean }>({
    loading: true,
  });
  useEffect(() => {
    let current = true;
    setState({ loading: true });
    load().then(
      (data) => {
        if (current) setState({ data, loading: false });
      },
      (error) => {
        if (current) setState({ error, loading: false });
      },
    );
    return () => {
      current = false;
    };
  }, dependencies);
  return state;
}

export function useRoute() {
  const [route, setRoute] = useState(window.location.hash.slice(1) || '/operations');
  useEffect(() => {
    const update = () => setRoute(window.location.hash.slice(1) || '/operations');
    window.addEventListener('hashchange', update);
    // The hash may change between the first render and this subscription (the demo
    // launch link rewrites it in an earlier effect), so read it once more here.
    update();
    return () => window.removeEventListener('hashchange', update);
  }, []);
  return route;
}
