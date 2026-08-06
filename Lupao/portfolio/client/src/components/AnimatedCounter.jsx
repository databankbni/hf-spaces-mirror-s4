import { useEffect, useRef, useState } from 'react';

/**
 * AnimatedCounter — counts from 0 to `value` using an ease-out cubic,
 * matching the v5 portfolio's stat counters. Re-runs whenever `value`
 * changes (e.g. after the dashboard updates stats).
 */
export default function AnimatedCounter({ value, duration = 1400, className = '' }) {
  const [display, setDisplay] = useState(0);
  const frame = useRef(null);

  useEffect(() => {
    const target = Number(value) || 0;
    const start = performance.now();

    const step = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(Math.round(eased * target));
      if (progress < 1) frame.current = requestAnimationFrame(step);
    };

    frame.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame.current);
  }, [value, duration]);

  return <span className={className}>{display}</span>;
}
