// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

const BADGE_COLOR = {
  green: { color: 'var(--green)', bg: 'rgba(52,211,153,.08)', border: 'rgba(52,211,153,.2)' },
  amber: { color: 'var(--amber)', bg: 'rgba(232,168,56,.08)', border: 'rgba(232,168,56,.2)' },
  blue: { color: 'var(--blue)', bg: 'rgba(96,165,250,.08)', border: 'rgba(96,165,250,.2)' },
  rose: { color: '#fb7185', bg: 'rgba(251,113,133,.08)', border: 'rgba(251,113,133,.2)' },
};

export default function Now() {
  usePageTheme('now');
  const containerRef = useRef(null);
  const [now, setNow] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/site-settings')
      .then(({ data }) => setNow(data.settings.now || {}))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  const sections = [
    { key: 'building', label: 'Building', items: now?.building || [] },
    { key: 'reading', label: 'Reading', items: now?.reading || [] },
    { key: 'learning', label: 'Learning', items: now?.learning || [] },
  ];

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[800px] px-6 pt-14">
        <div className="rv eyebrow">Status</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>Now</h1>
        <p className="rv text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          A living snapshot. Last updated: <strong style={{ color: 'var(--text)' }}>{now?.updatedLabel || '—'}</strong>
        </p>
      </div>

      <div className="mx-auto max-w-[640px] px-6 py-10">
        {sections.map((section) => (
          <div key={section.key} className="mb-9">
            <div className="mb-3.5 border-b pb-2 font-mono text-[9.5px] uppercase tracking-[0.16em]" style={{ color: 'var(--text3)', borderColor: 'var(--border)' }}>
              {section.label}
            </div>
            {section.items.length === 0 && (
              <p className="rv text-[12.5px]" style={{ color: 'var(--text2)' }}>Nothing here yet.</p>
            )}
            {section.items.map((item, i) => {
              const badge = BADGE_COLOR[item.badgeType] || BADGE_COLOR.green;
              return (
                <div
                  key={i}
                  className="rv flex gap-2.5 py-3"
                  style={{ borderBottom: i < section.items.length - 1 ? '1px solid var(--border)' : 'none' }}
                >
                  <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-[14px]" style={{ background: 'var(--bg2)', border: '1px solid var(--border)' }}>
                    {item.icon}
                  </div>
                  <div>
                    <div className="mb-0.5 flex flex-wrap items-center gap-1.5 text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>
                      {item.title}
                      {item.badge && (
                        <span className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[9.5px]" style={{ color: badge.color, background: badge.bg, borderColor: badge.border }}>
                          {item.badge}
                        </span>
                      )}
                    </div>
                    <div className="text-[12px]" style={{ color: 'var(--text2)' }}>{item.description}</div>
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
