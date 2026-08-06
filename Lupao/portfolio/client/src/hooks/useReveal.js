import { useEffect, useRef } from 'react';

export default function useReveal(passedRef, deps = []) {
  const internalRef = useRef(null);
  const ref = passedRef || internalRef;
  useEffect(() => {
    const obs = new IntersectionObserver(
      entries => entries.forEach(e => {
        if (e.isIntersecting) { e.target.classList.add('vis'); obs.unobserve(e.target); }
      }),
      { threshold: 0.1 }
    );
    const els = ref.current?.querySelectorAll('.rv');
    els?.forEach(el => obs.observe(el));
    return () => obs.disconnect();
  }, deps);
  return ref;
}
