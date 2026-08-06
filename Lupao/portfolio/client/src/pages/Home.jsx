import { useState, useEffect, useMemo, useRef } from 'react';
import { Link } from 'react-router-dom';
import {
  FaAddressBook, FaBookOpen, FaBriefcase, FaClock,
  FaFolderOpen, FaHouse, FaInfo, FaNewspaper,
  FaArrowRight, FaEnvelope, FaPhone, FaLinkedin,
  FaGlobe, FaGraduationCap, FaCode, FaRocket,
  FaArrowUpRightFromSquare, FaMapPin,
} from 'react-icons/fa6';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import AnimatedCounter from '../components/AnimatedCounter';
import EngagementSection from '../components/EngagementSection';
import { fallbackSettings, fallbackPosts, fallbackProjects } from '../data/fallbackPortfolioData';

const SLIDE_THEME = {
  amber:  { color: '#f7b733', border: 'rgba(247,183,51,.34)', bg: 'rgba(247,183,51,.11)' },
  indigo: { color: '#a5b4fc', border: 'rgba(165,180,252,.34)', bg: 'rgba(165,180,252,.11)' },
  green:  { color: '#6ee7b7', border: 'rgba(110,231,183,.34)', bg: 'rgba(110,231,183,.11)' },
  violet: { color: '#c4b5fd', border: 'rgba(196,181,253,.34)', bg: 'rgba(196,181,253,.11)' },
};

const SLIDE_DURATION = 5500;

const LOCAL_HERO_MEDIA = [
  '/portfolio-media/brian-portfolio-01.jpeg',
  '/portfolio-media/brian-portfolio-02.jpeg',
  '/portfolio-media/brian-portfolio-03.jpeg',
  '/portfolio-media/brian-portfolio-04.jpeg',
  '/portfolio-media/brian-portfolio-05.jpeg',
  '/portfolio-media/brian-portfolio-06.jpeg',
  '/portfolio-media/brian-portfolio-video-01.mp4',
];

const PAGE_HERO_SLIDES = [
  { theme:"amber", image:"/portfolio-media/brian-portfolio-01.jpeg", tag:"Home", titleLines:["Brian Lupao","builds systems","that serve."], accentWord:"", subtitle:"Developer | Researcher | Systems Builder | featured story", ctaLabel:"Start exploring ->", ctaLink:"/", secondaryCtaLabel:"View projects", secondaryCtaLink:"/projects", pageLabel:"Home", countLabel:"7 main sections" },
  { theme:"indigo", image:"/portfolio-media/brian-portfolio-02.jpeg", tag:"Projects", titleLines:["AU","LecturePulse"], accentWord:"", subtitle:"Institutional AI | Africa University | featured story", ctaLabel:"Open projects ->", ctaLink:"/projects", secondaryCtaLabel:"Live systems", secondaryCtaLink:"/projects#live", pageLabel:"Projects", countLabel:"12+ systems" },
  { theme:"violet", image:"/portfolio-media/brian-portfolio-03.jpeg", tag:"Blog", titleLines:["Software","with a","human center."], accentWord:"", subtitle:"Health | Welfare | Public Systems | featured story", ctaLabel:"Read the blog ->", ctaLink:"/blog", secondaryCtaLabel:"Latest writing", secondaryCtaLink:"/blog", pageLabel:"Blog", countLabel:"24+ articles" },
  { theme:"green", image:"/portfolio-media/brian-portfolio-04.jpeg", tag:"About", titleLines:["Researcher","developer","and builder."], accentWord:"", subtitle:"Research | Governance | Digital Infrastructure | featured story", ctaLabel:"Meet Brian ->", ctaLink:"/about", secondaryCtaLabel:"Read story", secondaryCtaLink:"/about", pageLabel:"About", countLabel:"Profile details" },
  { theme:"amber", image:"/portfolio-media/brian-portfolio-05.jpeg", tag:"Experience", titleLines:["A timeline","of continuous","impact."], accentWord:"", subtitle:"Experience | Leadership | Impact | featured story", ctaLabel:"View experience ->", ctaLink:"/experience", secondaryCtaLabel:"CV timeline", secondaryCtaLink:"/experience", pageLabel:"Experience", countLabel:"4+ years" },
  { theme:"indigo", image:"/portfolio-media/brian-portfolio-06.jpeg", tag:"Now", titleLines:["What I am","building","today."], accentWord:"", subtitle:"Current | Workbench | Focus | featured story", ctaLabel:"See now ->", ctaLink:"/now", secondaryCtaLabel:"Active work", secondaryCtaLink:"/now", pageLabel:"Now", countLabel:"Current focus" },
  { theme:"green", mediaUrl:"/portfolio-media/brian-portfolio-video-01.mp4", tag:"Contact", titleLines:["Let's build","the next","system."], accentWord:"", subtitle:"Contact | Hire | Collaborate | featured story", ctaLabel:"Get in touch ->", ctaLink:"/contact", secondaryCtaLabel:"Schedule call", secondaryCtaLink:"/contact", pageLabel:"Contact", countLabel:"Reach out" },
];

const SLIDE_SECTION_KEYS = ['home','projects','blog','about','experience','now','contact'];

function SmartLink({ href, children, ...props }) {
  const target = href || '#';
  const isExternal = /^https?:\/\//.test(target);
  return isExternal ? <a href={target} target="_blank" rel="noreferrer" {...props}>{children}</a> : <Link to={target} {...props}>{children}</Link>;
}

function formatDate(value) {
  if (!value) return 'Recently';
  return new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function normalizeHeroSlides(source = []) {
  const incomingSlides = Array.isArray(source) && source.length ? source : PAGE_HERO_SLIDES;
  return incomingSlides.map((incoming, index) => {
    const fallback = PAGE_HERO_SLIDES[index] || PAGE_HERO_SLIDES[0] || {};
    const merged = { ...fallback, ...incoming };
    const fallbackMedia = LOCAL_HERO_MEDIA[index % LOCAL_HERO_MEDIA.length];
    const media = merged.image || merged.imageUrl || merged.mediaUrl || fallback.image || fallback.mediaUrl || fallbackMedia;
    const titleLines = Array.isArray(merged.titleLines) && merged.titleLines.length ? merged.titleLines : fallback.titleLines;
    return {
      ...merged, titleLines,
      tag: merged.tag || fallback.tag, subtitle: merged.subtitle || fallback.subtitle,
      ctaLabel: merged.ctaLabel || fallback.ctaLabel, ctaLink: merged.ctaLink || fallback.ctaLink,
      secondaryCtaLabel: merged.secondaryCtaLabel || fallback.secondaryCtaLabel, secondaryCtaLink: merged.secondaryCtaLink || fallback.secondaryCtaLink,
      pageLabel: merged.pageLabel || fallback.pageLabel, countLabel: merged.countLabel || fallback.countLabel,
      theme: merged.theme || fallback.theme,
      image: merged.image || (!merged.mediaUrl ? media : fallback.image || fallbackMedia),
      mediaUrl: merged.mediaUrl || (String(media).match(/\.(mp4|webm|ogg)(\?|$)/i) ? media : undefined),
    };
  });
}

/* ─── Slide Content Sections ─── */

function HomeContent({ stats }) {
  return (
    <div className="slide-content-section slide-home-content">
      <h2 className="slide-content-title">Portfolio Overview</h2>
      <p className="slide-content-desc">Full-stack developer, MSc researcher, and student leader at Africa University. Building production systems across health, education, governance, and AI — serving 4,000+ students and multiple institutions.</p>
      <div className="home-channel-stats rv">
        <StatCard value={stats.projects} label="Systems shipped" />
        <StatCard value={stats.articles} label="Writing pieces" />
        <StatCard value={stats.papers} label="Research outputs" />
        <StatCard value={stats.years} label="Years building" />
      </div>
    </div>
  );
}

function ProjectsContent({ projects }) {
  return (
    <div className="slide-content-section slide-projects-content">
      <h2 className="slide-content-title">Live Systems & Projects</h2>
      <p className="slide-content-desc">Production platforms deployed across academic feedback, health technology, student governance, and AI workflows.</p>
      <div className="slide-projects-grid">
        {projects.map((p) => (
          <SmartLink key={p._id || p.slug || p.title} href={p.liveDemo || p.link || '/projects'} className="slide-project-card">
            <div className="slide-project-icon-wrap">
              <span className="slide-project-icon">{p.icon || '⚡'}</span>
              <span className={`slide-project-status ${p.status === 'active' || !p.status ? 'live' : ''}`}>{p.status || 'Live'}</span>
            </div>
            <div className="slide-project-info">
              <h3>{p.title}</h3>
              <p>{p.description}</p>
              <div className="slide-project-tags">{(p.tags || []).slice(0, 3).map(t => <span key={t}>{t}</span>)}</div>
            </div>
            <FaArrowRight className="slide-project-arrow" />
          </SmartLink>
        ))}
      </div>
      <Link to="/projects" className="slide-view-all">View all projects <FaArrowRight /></Link>
    </div>
  );
}

function BlogContent({ posts }) {
  return (
    <div className="slide-content-section slide-blog-content">
      <h2 className="slide-content-title">Latest Writing</h2>
      <p className="slide-content-desc">Essays, technical notes, research reflections, and institutional technology thinking behind the systems I build.</p>
      <div className="slide-blog-grid">
        {posts.map((post) => (
          <Link key={post._id || post.slug} to={`/blog/${post.slug}`} className="slide-blog-card">
            <div className="slide-blog-badge">{post.category || 'Writing'}</div>
            <h3>{post.title}</h3>
            <p>{post.summary || post.excerpt || 'A portfolio essay by Brian Lupao.'}</p>
            <div className="slide-blog-meta">
              <span><FaClock /> {post.readTime || 5} min</span>
              <span>{formatDate(post.publishedAt)}</span>
              <span>{post.likes || 0} reactions</span>
            </div>
          </Link>
        ))}
      </div>
      <Link to="/blog" className="slide-view-all">Read all posts <FaArrowRight /></Link>
    </div>
  );
}

function AboutContent({ settings }) {
  const about = settings?.about || {};
  const bio = about.bio || ["Full-stack developer, researcher, and student leader at Africa University building systems that serve students and institutions across Southern Africa."];
  const education = about.education || [{ degree: 'MSc Computer Science', school: 'Africa University', years: '2024 – present' }];
  return (
    <div className="slide-content-section slide-about-content">
      <h2 className="slide-content-title">About Brian Lupao</h2>
      <div className="slide-about-bio">
        {(Array.isArray(bio) ? bio : [bio]).map((paragraph, i) => <p key={i}>{paragraph}</p>)}
      </div>
      <div className="slide-about-cards">
        <div className="slide-about-card">
          <FaGraduationCap className="slide-about-card-icon" />
          <h4>Education</h4>
          {education.map((e, i) => <div key={i} className="slide-about-edu"><strong>{e.degree}</strong><span>{e.school} · {e.years}</span></div>)}
        </div>
        <div className="slide-about-card">
          <FaCode className="slide-about-card-icon" />
          <h4>Research Interests</h4>
          <p>{about.researchInterests || 'AI governance · EdTech · Digital infrastructure · Open-source for the Global South'}</p>
        </div>
        <div className="slide-about-card">
          <FaMapPin className="slide-about-card-icon" />
          <h4>Location</h4>
          <p>{about.location || 'Mutare, Zimbabwe'}</p>
          <p>{about.institution || 'Africa University'}</p>
        </div>
      </div>
      <Link to="/about" className="slide-view-all">Full profile <FaArrowRight /></Link>
    </div>
  );
}

function ExperienceContent({ settings }) {
  const experiences = settings?.experience || [];
  const links = [
    { label: 'AU SRC Official', url: 'https://africau.edu/campus-life/student-representation-council/', icon: FaGlobe },
    { label: 'AU News – SRC Election', url: 'https://aunews.africau.edu/leadership-with-purpose-africa-university-elects-new-src-team-to-champion-student-voices/', icon: FaGlobe },
    { label: 'AUSP Portal', url: 'https://www.ausp.africa/', icon: FaGlobe },
    { label: 'AUSP – DevelopmentAid', url: 'https://www.developmentaid.org/organizations/view/602984/african-union-students-platform-ausp', icon: FaGlobe },
  ];
  return (
    <div className="slide-content-section slide-experience-content">
      <h2 className="slide-content-title">Experience Timeline</h2>
      <p className="slide-content-desc">Professional and academic timeline across software engineering, institutional systems, student leadership, and applied research.</p>
      <div className="slide-timeline">
        {experiences.slice(0, 4).map((exp, i) => (
          <div key={i} className="slide-timeline-item">
            <div className="slide-timeline-dot" />
            <div className="slide-timeline-card">
              <span className="slide-timeline-date">{exp.dateRange}</span>
              <h4>{exp.title}</h4>
              <p className="slide-timeline-company">{exp.company}</p>
              <p>{exp.description}</p>
              <div className="slide-project-tags">{(exp.tags || []).map(t => <span key={t}>{t}</span>)}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="slide-experience-links">
        <h4>Verified Links</h4>
        <div className="slide-links-row">
          {links.map((l) => {
            const Icon = l.icon;
            return <a key={l.label} href={l.url} target="_blank" rel="noreferrer" className="slide-ext-link"><Icon /> {l.label} <FaArrowUpRightFromSquare /></a>;
          })}
        </div>
      </div>
      <Link to="/experience" className="slide-view-all">Full timeline <FaArrowRight /></Link>
    </div>
  );
}

function NowContent({ settings }) {
  const now = settings?.now || {};
  const sections = [
    { key: 'building', label: 'Building', emoji: '🔨' },
    { key: 'reading', label: 'Reading', emoji: '📚' },
    { key: 'learning', label: 'Learning', emoji: '🧠' },
  ];
  return (
    <div className="slide-content-section slide-now-content">
      <h2 className="slide-content-title">What I'm Working On Now</h2>
      <p className="slide-content-desc">Current priorities, active systems, and research direction. Always building, always available for new challenges.</p>
      <div className="slide-now-status">
        <FaRocket className="slide-now-rocket" />
        <div>
          <strong>Status: Actively Building</strong>
          <span>Open to projects, employment & collaboration</span>
        </div>
      </div>
      <div className="slide-now-grid">
        {sections.map(({ key, label, emoji }) => {
          const items = now[key] || [];
          if (!items.length) return null;
          return (
            <div key={key} className="slide-now-section">
              <h4>{emoji} {label}</h4>
              {items.map((item, i) => (
                <div key={i} className="slide-now-item">
                  <span className="slide-now-item-icon">{item.icon}</span>
                  <div>
                    <strong>{item.title}</strong>
                    <p>{item.description}</p>
                  </div>
                  {item.badge && <span className={`slide-now-badge badge-${item.badgeType || 'green'}`}>{item.badge}</span>}
                </div>
              ))}
            </div>
          );
        })}
      </div>
      <Link to="/now" className="slide-view-all">Full workbench <FaArrowRight /></Link>
    </div>
  );
}

function ContactContent() {
  return (
    <div className="slide-content-section slide-contact-content">
      <h2 className="slide-content-title">Get In Touch</h2>
      <p className="slide-content-desc">Open for collaborations, internships, system design, AI governance work, research support, and product development.</p>
      <div className="slide-contact-cards">
        <a href="mailto:lupaobrian98@gmail.com" className="slide-contact-card">
          <FaEnvelope className="slide-contact-icon" />
          <div><strong>Personal Email</strong><span>lupaobrian98@gmail.com</span></div>
        </a>
        <a href="tel:+263784529134" className="slide-contact-card">
          <FaPhone className="slide-contact-icon" />
          <div><strong>Phone</strong><span>+263 78 452 9134</span></div>
        </a>
        <a href="https://linkedin.com/in/brian-lupao" target="_blank" rel="noreferrer" className="slide-contact-card">
          <FaLinkedin className="slide-contact-icon" />
          <div><strong>LinkedIn</strong><span>Brian Lupao</span></div>
        </a>
        <a href="mailto:lupaob@africau.edu" className="slide-contact-card">
          <FaEnvelope className="slide-contact-icon" />
          <div><strong>Institutional Email</strong><span>lupaob@africau.edu</span></div>
        </a>
      </div>
      <Link to="/contact" className="slide-view-all">Full contact page <FaArrowRight /></Link>
    </div>
  );
}

/* ─── Main Home Component ─── */

export default function Home() {
  usePageTheme('home');
  const containerRef = useRef(null);
  const [settings, setSettings] = useState(fallbackSettings);
  const [posts, setPosts] = useState(fallbackPosts.slice(0, 5));
  const [projects, setProjects] = useState(fallbackProjects.slice(0, 6));
  const [loading, setLoading] = useState(true);
  const [slide, setSlide] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [progressKey, setProgressKey] = useState(0);
  const timerRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const [settingsRes, postsRes, projectsRes] = await Promise.all([
          api.get('/site-settings'),
          api.get('/posts', { params: { status: 'published', limit: 5 } }),
          api.get('/projects'),
        ]);
        setSettings(settingsRes.data.settings || fallbackSettings);
        setPosts((postsRes.data.posts?.length ? postsRes.data.posts : fallbackPosts).slice(0, 5));
        setProjects((projectsRes.data.projects?.length ? projectsRes.data.projects : fallbackProjects).slice(0, 6));
      } catch {
        setSettings(fallbackSettings);
        setPosts(fallbackPosts.slice(0, 5));
        setProjects(fallbackProjects.slice(0, 6));
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  useReveal(containerRef, [loading, slide]);

  const slides = useMemo(() => normalizeHeroSlides(settings?.heroSlides), [settings?.heroSlides]);
  const total = slides.length;
  const current = slides[slide] || slides[0] || {};
  const theme = SLIDE_THEME[current.theme] || SLIDE_THEME.amber;
  const stats = settings?.stats || { papers: 0, projects: 0, articles: 0, years: 0 };

  useEffect(() => {
    if (!playing || total < 2) return undefined;
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      setSlide((value) => (value + 1) % total);
      setProgressKey((value) => value + 1);
    }, SLIDE_DURATION);
    return () => clearTimeout(timerRef.current);
  }, [slide, total, playing]);

  const goSlide = (index) => {
    if (!total) return;
    setSlide(((index % total) + total) % total);
    setProgressKey((value) => value + 1);
  };

  if (loading) {
    return <div className="page-enter home-channel-page"><div className="home-channel-loading">Loading Brian Lupao channel...</div></div>;
  }

  const sectionKey = (current.tag || 'home').toLowerCase();

  return (
    <div ref={containerRef} className="page-enter home-channel-page">
      <main className="portfolio-showcase-main">
        {total > 0 && (
          <section className="portfolio-showcase-layout rv">
            <div className="showcase-display-canvas">
              <div className="showcase-display-frame">
                {slides.map((item, index) => {
                  const mediaSrc = item.image || item.imageUrl || item.mediaUrl || LOCAL_HERO_MEDIA[index % LOCAL_HERO_MEDIA.length];
                  const isVideo = /\.(mp4|webm|ogg)$/i.test(mediaSrc || '');
                  const active = index === slide;
                  return (
                    <div key={index} className="showcase-slide" style={{ opacity: active ? 1 : 0 }}>
                      {isVideo ? <video src={mediaSrc} autoPlay muted loop playsInline /> : <img src={mediaSrc} alt="" loading={index === 0 ? 'eager' : 'lazy'} />}
                    </div>
                  );
                })}
                <div className="showcase-scrim" />
                <div className="showcase-copy">
                  {current.tag && <span style={{ color: theme.color, borderColor: theme.border, background: theme.bg }}>{current.tag}</span>}
                  <h1>{(current.titleLines || []).join(' ')} {current.accentWord && <em style={{ color: theme.color }}>{current.accentWord}</em>}</h1>
                  <p>{current.subtitle}</p>
                  <div className="showcase-actions">
                    {current.ctaLabel && <SmartLink href={current.ctaLink} className="showcase-btn-primary">{current.ctaLabel}</SmartLink>}
                    {current.secondaryCtaLabel && <SmartLink href={current.secondaryCtaLink} className="showcase-btn-secondary">{current.secondaryCtaLabel}</SmartLink>}
                  </div>
                </div>

                <div className="showcase-dots">
                  {slides.map((_, idx) => (
                    <button key={idx} className={`showcase-dot ${idx === slide ? 'active' : ''}`} onClick={() => goSlide(idx)} aria-label={`Go to slide ${idx + 1}`}></button>
                  ))}
                </div>
              </div>
            </div>

            <aside className="showcase-interactive-index">
              <div className="showcase-interactive-index-head">Portfolio Index</div>
              {slides.map((item, index) => {
                const mediaSrc = item.image || item.imageUrl || item.mediaUrl || LOCAL_HERO_MEDIA[index % LOCAL_HERO_MEDIA.length];
                const thumbSrc = /\.(mp4|webm|ogg)$/i.test(mediaSrc || '') ? LOCAL_HERO_MEDIA[index % 6] : mediaSrc;
                return (
                  <button key={index} type="button" onClick={() => goSlide(index)} className={index === slide ? 'is-active' : ''}>
                    <span className="showcase-index-thumb" style={{ backgroundImage: 'url(' + thumbSrc + ')' }}></span>
                    <div>
                      <strong>{item.pageLabel || (item.titleLines || ['Portfolio page']).join(' ')}</strong>
                      <small>{item.countLabel || item.tag || 'Portfolio section'}</small>
                    </div>
                  </button>
                );
              })}
            </aside>
          </section>
        )}

        {/* ─── Slide Content Section ─── */}
        <section className="slide-content-wrapper rv">
          {slide === 0 && <HomeContent stats={stats} />}
          {slide === 1 && <ProjectsContent projects={projects} />}
          {slide === 2 && <BlogContent posts={posts} />}
          {slide === 3 && <AboutContent settings={settings} />}
          {slide === 4 && <ExperienceContent settings={settings} />}
          {slide === 5 && <NowContent settings={settings} />}
          {slide === 6 && <ContactContent />}

          {/* Engagement bar for this section */}
          <EngagementSection pageSlug={sectionKey} />
        </section>
      </main>
    </div>
  );
}

function StatCard({ value, label }) {
  return <div className="home-stat-card"><strong><AnimatedCounter value={value} /></strong><span>{label}</span></div>;
}
