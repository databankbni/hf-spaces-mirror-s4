// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

export default function About() {
  usePageTheme('about');
  const containerRef = useRef(null);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/site-settings')
      .then(({ data }) => setSettings(data.settings))
      .finally(() => setLoading(false));
  }, []);

  useReveal(containerRef, [loading]);

  const about = settings?.about || {};
  const social = settings?.social || {};
  const publications = settings?.publications || [];
  const awards = settings?.awards || [];

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[800px] px-6 pt-14">
        <div className="rv eyebrow">Background</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>About</h1>
        <p className="rv text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Developer, researcher, builder.{about.location ? ` Based in ${about.location}.` : ''}
        </p>
      </div>

      <div className="mx-auto grid max-w-[800px] grid-cols-[180px_1fr] gap-12 px-6 py-10">
        {/* Sidebar */}
        <div className="rv">
          <div className="mb-4 flex h-[140px] w-[140px] items-center justify-center rounded-2xl font-serif text-5xl italic text-white" style={{ background: 'linear-gradient(135deg, var(--accent), var(--accent2))' }}>
            BL
          </div>
          <div className="mb-3.5 space-y-1 text-[12px] leading-[2]" style={{ color: 'var(--text2)' }}>
            {about.location && <div>📍 {about.location}</div>}
            {about.institution && <div>🎓 {about.institution}</div>}
            {about.email && <div>✉️ {about.email}</div>}
          </div>
          <div className="flex flex-col gap-1.5">
            {social.linkedin && <SocialLink href={social.linkedin}>↗ LinkedIn</SocialLink>}
            {social.github && <SocialLink href={social.github}>↗ GitHub</SocialLink>}
            {social.scholar && <SocialLink href={social.scholar}>↗ Google Scholar</SocialLink>}
            {social.cvUrl && <SocialLink href={social.cvUrl}>↗ Download CV</SocialLink>}
          </div>
        </div>

        {/* Bio */}
        <div className="rv">
          <h3 className="heading-display mb-2 text-[1.1rem]">Hello, I'm Brian.</h3>
          {(about.bio || []).map((p, i) => (
            <p key={i} className="mb-2 text-[13.5px] leading-[1.8]" style={{ color: 'var(--text2)' }}>{p}</p>
          ))}

          {about.researchInterests && (
            <>
              <h3 className="heading-display mb-2 mt-6 text-[1.1rem]">Research interests</h3>
              <p className="mb-2 text-[13.5px] leading-[1.8]" style={{ color: 'var(--text2)' }}>{about.researchInterests}</p>
            </>
          )}

          {(about.education || []).length > 0 && (
            <>
              <h3 className="heading-display mb-2 mt-6 text-[1.1rem]">Education</h3>
              {about.education.map((e, i) => (
                <div key={i} className="py-3" style={{ borderBottom: i < about.education.length - 1 ? '1px solid var(--border)' : 'none' }}>
                  <div className="text-[13.5px] font-medium" style={{ color: 'var(--text)' }}>{e.degree}</div>
                  <div className="my-0.5 text-[12.5px]" style={{ color: 'var(--accent)' }}>{e.school}</div>
                  <div className="font-mono text-[10.5px]" style={{ color: 'var(--text3)' }}>{e.years}</div>
                </div>
              ))}
            </>
          )}
        </div>
      </div>

      {/* Publications */}
      {publications.length > 0 && (
        <div className="mx-auto max-w-[800px] px-6 pb-10">
          <div className="rv heading-display mb-4 text-[1.3rem]">Publications</div>
          <div className="rv space-y-2.5">
            {publications
              .slice()
              .sort((a, b) => (a.order || 0) - (b.order || 0))
              .map((p) => (
                <div key={p._id} className="surface rounded-xl p-4">
                  <div className="mb-1 flex flex-wrap items-center gap-2">
                    <span className="rounded-full border px-2 py-0.5 font-mono text-[9px] uppercase tracking-wide" style={{ borderColor: 'var(--border)', color: 'var(--text3)' }}>{p.type}</span>
                    <span className="font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{p.year}</span>
                    {p.status && p.status !== 'Published' && (
                      <span className="rounded-full border px-2 py-0.5 font-mono text-[9px]" style={{ borderColor: 'var(--border-a)', color: 'var(--accent)' }}>{p.status}</span>
                    )}
                  </div>
                  <div className="mb-1 font-serif text-[1rem] italic" style={{ color: 'var(--text)' }}>{p.title}</div>
                  <div className="text-[12.5px]" style={{ color: 'var(--text2)' }}>
                    {p.venue}
                    {p.coAuthors?.length > 0 && <> · {p.coAuthors.join(', ')}</>}
                  </div>
                  {(p.doi || p.link) && (
                    <a href={p.doi ? `https://doi.org/${p.doi}` : p.link} target="_blank" rel="noreferrer" className="mt-1.5 inline-block font-mono text-[11px] no-underline" style={{ color: 'var(--accent)' }}>
                      {p.doi ? `doi.org/${p.doi}` : 'View →'}
                    </a>
                  )}
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Awards */}
      {awards.length > 0 && (
        <div className="mx-auto max-w-[800px] px-6 pb-16">
          <div className="rv heading-display mb-4 text-[1.3rem]">Awards &amp; Recognition</div>
          <div className="rv grid grid-cols-2 gap-2.5">
            {awards
              .slice()
              .sort((a, b) => b.year - a.year)
              .map((a) => (
                <div key={a._id} className="surface rounded-xl p-4">
                  <div className="mb-2 text-2xl">{a.icon}</div>
                  <div className="mb-0.5 font-serif text-[0.95rem] italic" style={{ color: 'var(--text)' }}>{a.title}</div>
                  <div className="text-[12px]" style={{ color: 'var(--accent)' }}>{a.org}</div>
                  <div className="mt-1 font-mono text-[10px]" style={{ color: 'var(--text3)' }}>{a.year}</div>
                </div>
              ))}
          </div>
        </div>
      )}

      {!publications.length && !awards.length && <div className="pb-10" />}
    </div>
  );
}

function SocialLink({ href, children }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[12px] no-underline transition-all"
      style={{ borderColor: 'var(--border)', color: 'var(--text2)' }}
    >
      {children}
    </a>
  );
}
