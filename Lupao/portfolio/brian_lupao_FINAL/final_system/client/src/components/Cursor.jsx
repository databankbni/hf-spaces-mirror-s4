import { useEffect, useRef } from 'react';

export default function Cursor() {
  const dotRef = useRef(null);
  const ringRef = useRef(null);
  const mx = useRef(0);
  const my = useRef(0);
  const rx = useRef(0);
  const ry = useRef(0);
  const rafRef = useRef(null);

  useEffect(() => {
    const dot = dotRef.current;
    const ring = ringRef.current;
    if (!dot || !ring) return;

    const onMove = (e) => {
      mx.current = e.clientX;
      my.current = e.clientY;
      dot.style.left = mx.current + 'px';
      dot.style.top = my.current + 'px';
    };

    const loop = () => {
      rx.current += (mx.current - rx.current) * 0.1;
      ry.current += (my.current - ry.current) * 0.1;
      ring.style.left = rx.current + 'px';
      ring.style.top = ry.current + 'px';
      rafRef.current = requestAnimationFrame(loop);
    };

    const onEnter = () => dot.classList.add('expanded');
    const onLeave = () => dot.classList.remove('expanded');

    document.addEventListener('mousemove', onMove, { passive: true });
    document.querySelectorAll('a,button,input,textarea,select,[data-cursor]').forEach((el) => {
      el.addEventListener('mouseenter', onEnter);
      el.addEventListener('mouseleave', onLeave);
    });

    rafRef.current = requestAnimationFrame(loop);

    return () => {
      document.removeEventListener('mousemove', onMove);
      cancelAnimationFrame(rafRef.current);
    };
  }, []);

  return (
    <>
      <div id="cursor-dot" ref={dotRef} />
      <div id="cursor-ring" ref={ringRef} />
    </>
  );
}
