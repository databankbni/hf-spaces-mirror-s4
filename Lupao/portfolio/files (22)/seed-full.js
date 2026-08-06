require('dotenv').config();
const mongoose = require('mongoose');

const User = require('./models/usersModel');
const Post = require('./models/postsModel');
const Project = require('./models/projectsModel');
const SiteSettings = require('./models/siteSettingsModel');
const { doHash } = require('./utils/hashing');

/*
 * seed-full.js
 *
 * Run once after seedSiteSettings.js (or instead of it — this script
 * seeds SiteSettings too, so running just this file is sufficient for
 * a complete demo-ready database):
 *
 *   node --env-file=.env seed-full.js
 *
 * Seeds, in order:
 *   1. One admin user        (test@example.com / Test@123)
 *   2. SiteSettings singleton (hero slides, stats, about, now,
 *                               experience, publications, awards,
 *                               social, contact)
 *   3. Seven blog posts        (six published, one draft)
 *   4. Six projects             (five published, one draft)
 *
 * Safe to re-run: each section checks for existing data first and
 * skips if already present, so this won't create duplicates or wipe
 * dashboard edits you've already made.
 */

const slugify = (str) =>
  str
    .toLowerCase()
    .trim()
    .replace(/[^\w\s-]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-');

async function seedAdminUser() {
  const existing = await User.findOne({ email: 'test@example.com' });
  if (existing) {
    console.log('  ⏭  Admin user already exists — skipping');
    return existing;
  }
  const hashedPassword = await doHash('Test@123', 12);
  const user = await User.create({
    email: 'test@example.com',
    password: hashedPassword,
    role: 'admin',
    verified: true,
  });
  console.log('  ✅ Admin user created — test@example.com / Test@123');
  return user;
}

async function seedSiteSettings() {
  const existing = await SiteSettings.findOne({ singletonKey: 'main' });
  if (existing) {
    console.log('  ⏭  SiteSettings already seeded — skipping');
    return;
  }

  await SiteSettings.create({
    singletonKey: 'main',

    heroSlides: [
      {
        tag: 'Developer · Researcher · Builder',
        titleLines: ['I build things', 'for people', 'to'],
        accentWord: 'see.',
        subtitle:
          'Full-stack systems, academic research, and writing — built at Africa University, for African institutions.',
        ctaLabel: 'See my work →',
        ctaLink: 'projects',
        secondaryCtaLabel: 'Read the blog',
        secondaryCtaLink: 'blog',
        theme: 'amber',
      },
      {
        tag: 'Featured Project',
        titleLines: ['AU'],
        accentWord: 'LecturePulse',
        subtitle:
          'AI-powered institutional evaluation at Africa University — from student submissions to DVC executive briefings via Groq AI.',
        ctaLabel: 'View project →',
        ctaLink: 'projects',
        theme: 'indigo',
      },
      {
        tag: 'Based in Mutare, Zimbabwe',
        titleLines: ['Building', 'technology', 'for'],
        accentWord: 'Africa.',
        subtitle: 'Software by Africans, for African institutions. Open-source, context-aware, and built to last.',
        ctaLabel: 'About me →',
        ctaLink: 'about',
        secondaryCtaLabel: 'Get in touch',
        secondaryCtaLink: 'contact',
        theme: 'green',
      },
      {
        tag: 'Research · MSc 2025',
        titleLines: ['AI Governance', 'in Southern'],
        accentWord: 'Africa.',
        subtitle: 'Mapping AI policy maturity across 16 SADC states — scored index, data visualisations, policy brief.',
        ctaLabel: 'Read the paper →',
        ctaLink: 'blog',
        theme: 'violet',
      },
    ],

    stats: { papers: 7, projects: 12, articles: 24, years: 4 },

    now: {
      updatedLabel: 'November 2025',
      building: [
        {
          icon: '📊',
          title: 'AU LecturePulse',
          description: 'Finalising AI layer. Deploying to Render + Netlify this week.',
          badge: '⚡ Active',
          badgeType: 'green',
        },
        {
          icon: '🎓',
          title: 'Portfolio v5',
          description: 'Real blog reading experience, full CMS dashboard, deep per-page theming.',
          badge: '⚡ Active',
          badgeType: 'green',
        },
      ],
      reading: [
        {
          icon: '📚',
          title: 'The Alignment Problem',
          description: 'Brian Christian. Dense but crucial for thinking about ML safety.',
          badge: '📖 Ch. 7',
          badgeType: 'amber',
        },
        {
          icon: '📑',
          title: 'SADC EdTech Policy Literature',
          description: 'Building the literature review for my MSc dissertation.',
          badge: '📖 Ongoing',
          badgeType: 'amber',
        },
      ],
      learning: [
        {
          icon: '🤖',
          title: 'Prompt engineering & LLM APIs',
          description: 'Deep diving Groq, Claude, OpenAI for the LecturePulse AI layer.',
          badge: '✦ Learning',
          badgeType: 'blue',
        },
        {
          icon: '🎨',
          title: 'Advanced CSS & animation',
          description: 'Committing to understanding this at a deeper level.',
          badge: '✦ Learning',
          badgeType: 'blue',
        },
      ],
    },

    about: {
      bio: [
        "I'm a full-stack developer and academic researcher at Africa University in Mutare, Zimbabwe. My work sits at the intersection of software engineering, institutional governance, and technology policy in the African context.",
        'I build systems that solve real institutional problems — from student welfare platforms to AI-powered evaluation tools — and write about the broader implications of these technologies across Southern Africa.',
      ],
      researchInterests:
        'AI governance and policy · Digital infrastructure in African higher education · EdTech and institutional intelligence · Open-source software for the Global South',
      education: [
        { degree: 'MSc Computer Science (in progress)', school: 'Africa University', years: '2024 – present' },
        { degree: 'BSc Computer Science & Information Systems', school: 'Africa University', years: '2020 – 2024' },
      ],
      location: 'Mutare, Zimbabwe',
      institution: 'Africa University',
      email: 'lupaob@africau.edu',
    },

    experience: [
      {
        dateRange: '2024 – Present',
        title: 'MSc Researcher & Systems Developer',
        company: 'Africa University — Mutare, Zimbabwe',
        description:
          'Leading development of AU LecturePulse. Conducting research on AI governance in SADC higher education. Supervising undergraduate capstones.',
        tags: ['Research', 'Full-stack', 'Lead'],
        order: 0,
      },
      {
        dateRange: '2023 – 2024',
        title: 'Student Systems Developer',
        company: 'Africa University IT Department',
        description:
          'Designed and built SSFWS — Student Services Feedback & Welfare System. Real-time chat, role-based dashboards, WhatsApp notifications. Deployed serving 4,000+ students.',
        tags: ['MERN', 'Socket.io', 'Twilio'],
        order: 1,
      },
      {
        dateRange: '2022 – 2023',
        title: 'Research Assistant',
        company: 'Centre for AI & Society Studies — Harare',
        description:
          'Comparative study of AI readiness across Southern African nations. Co-authored two conference papers on digital governance.',
        tags: ['Research', 'Python', 'Analysis'],
        order: 2,
      },
      {
        dateRange: '2021',
        title: 'Junior Web Developer (Internship)',
        company: 'TechZim Labs — Harare',
        description: 'Built React frontends, participated in code reviews and agile sprint planning.',
        tags: ['React', 'Node.js', 'Agile'],
        order: 3,
      },
    ],

    publications: [
      {
        title: 'Mapping AI Governance Maturity Across SADC Higher Education Institutions',
        venue: 'IEEE AFRICON 2025',
        year: 2025,
        type: 'Conference Paper',
        status: 'Published',
        doi: '10.1109/AFRICON.2025.001',
        link: '',
        coAuthors: ['S. Mutimba'],
        order: 0,
      },
      {
        title: 'Data Infrastructure as a Determinant of Institutional Decision Quality',
        venue: 'African Journal of Educational Technology',
        year: 2024,
        type: 'Journal Article',
        status: 'Published',
        doi: '10.1234/ajet.2024.045',
        link: '',
        coAuthors: [],
        order: 1,
      },
      {
        title: 'Welfare Signal Detection in Low-Connectivity Campus Environments',
        venue: 'Southern African Conference on EdTech',
        year: 2024,
        type: 'Conference Paper',
        status: 'Published',
        doi: '',
        link: '',
        coAuthors: ['J. Phiri'],
        order: 2,
      },
    ],

    awards: [
      { icon: '🏆', title: 'Best Student Paper Award', org: 'IEEE AFRICON', year: 2025, description: '', order: 0 },
      { icon: '🎓', title: "Dean's List", org: 'Africa University', year: 2023, description: '', order: 1 },
      {
        icon: '💡',
        title: 'Innovation Showcase Winner',
        org: 'Africa University IT Department',
        year: 2024,
        description: 'For SSFWS — Student Services Feedback & Welfare System.',
        order: 2,
      },
    ],

    social: {
      linkedin: 'https://linkedin.com/in/brianlupao',
      github: 'https://github.com/brianlupao123',
      scholar: '',
      cvUrl: '',
    },

    contact: {
      email: 'lupaob@africau.edu',
      institution: 'Africa University, Mutare',
      linkedin: 'linkedin.com/in/brianlupao',
      responseTime: 'Usually within 48 hours',
      collaborationNote: 'Research partnerships · Consulting · Speaking · Guest writing',
    },
  });

  console.log('  ✅ SiteSettings seeded');
}

async function seedPosts(authorId) {
  const count = await Post.countDocuments();
  if (count > 0) {
    console.log(`  ⏭  ${count} post(s) already exist — skipping`);
    return;
  }

  const posts = [
    {
      title: 'The Digital Governance Gap: Why African Universities Are Still Making Decisions Blind',
      category: 'Research',
      summary:
        'Data infrastructure disparities are shaping institutional decision-making across Southern African higher education — and the consequences are more serious than most policy frameworks acknowledge.',
      content: `When a department head at a mid-sized Southern African university wants to know whether a policy change improved student outcomes, the answer often comes not from a dashboard, but from a phone call with a colleague, a stack of printouts from a legacy system, or worse — a best guess.

This isn't a failure of intelligence or effort. It is a structural problem: most African universities lack the data infrastructure to answer institutional questions with institutional data.

## What we mean by "data blindness"

The term *data blindness* refers not to a total absence of data, but to the conditions that prevent available data from being used in institutional decisions.

- **Fragmentation:** data exists in disconnected silos — one system for finance, another for registration, another for welfare
- **Inaccessibility:** the data that exists is locked behind administrative bottlenecks
- **Latency:** by the time data is usable, the decision it was meant to inform has already been made

> "The problem isn't that African universities don't generate data. They generate enormous amounts of it. The problem is that the data never becomes information."

## The institutional cost

Without real-time data on student load or facility utilisation, budget cycles rely on stale projections. Student welfare is where this causes the most direct harm — early warning signs remain invisible until a formal incident report is filed.

### Welfare blind spots

This was one of the problems that motivated the SSFWS project at Africa University: building a welfare system that made latent signals visible, in real-time, to the people who needed to act on them.

## What good looks like

Institutions making progress treat integration as a first-order problem, design for actual decision-makers (not IT administrators), and build for low-bandwidth, intermittent-connectivity environments — because real-world African institutional networks are not the networks enterprise software assumes.

---

The Digital Governance Gap is not inevitable. It is a consequence of design choices. Making different choices, and building the tools that institutional Africa actually needs, is the work.`,
      coverImage: '',
      tags: ['AI', 'Governance', 'Africa'],
      status: 'published',
      readTime: 8,
      views: 342,
      publishedAt: new Date('2025-10-15T10:00:00Z'),
    },
    {
      title: 'Building a MERN App That Actually Scales: Lessons From AU LecturePulse',
      category: 'Development',
      summary: 'Six months of building, breaking, and rebuilding — the architectural decisions that mattered most.',
      content: `Six months into building AU LecturePulse, the architectural decisions that mattered most weren't the ones I expected going in.

## Database design

Schema flexibility mattered more than normalization purity. Evaluation submissions nest naturally — trying to force them into a rigid relational shape added complexity without adding value.

## Real-time layers

Socket.io needed careful room management. Clients reconnecting mid-session caused duplicate room joins that silently doubled message delivery until I added explicit room-leave handling on disconnect.

## What I'd do differently

Start with the access-pattern questions (who reads this, how often, from what device, on what network) before the schema questions. The schema falls out of the access patterns, not the other way around.`,
      coverImage: '',
      tags: ['MERN', 'Architecture'],
      status: 'published',
      readTime: 12,
      views: 218,
      publishedAt: new Date('2025-09-03T10:00:00Z'),
    },
    {
      title: 'AI Is Not Coming for African Developers — But Indifference Might Be',
      category: 'Opinion',
      summary: 'Why the displacement narrative misses who actually gets left out of the tools being built.',
      content: `The conversation about AI and developer jobs misses a more urgent question for African contexts: not "will AI replace us," but "are we even being designed for."

## Who gets left out

Most AI coding tools assume reliable high-bandwidth connectivity, USD-denominated pricing, and English-first documentation. None of these assumptions hold uniformly across the continent.

## The real risk

The risk isn't replacement — it's exclusion by default. Tools built without African contexts in mind don't actively exclude African developers; they just never account for them, which has the same practical effect.

## What changes that

Building tools *from* African contexts — not just *for* them — is the only way this gap closes. That's the work.`,
      coverImage: '',
      tags: ['AI', 'Africa', 'Opinion'],
      status: 'published',
      readTime: 7,
      views: 156,
      publishedAt: new Date('2025-07-29T10:00:00Z'),
    },
    {
      title: "Socket.io in Production: What the Tutorials Don't Warn You About",
      category: 'Technology',
      summary: "Room management, reconnection logic, and memory leaks — patterns I wish I knew from the start.",
      content: `Real-time systems fail in ways tutorials rarely show, because tutorials don't run for six months under real network conditions.

## Reconnection logic

Mobile clients on intermittent connectivity reconnect constantly. Without idempotent room-join handling, this silently doubled message delivery for affected users.

## Memory leaks

Forgotten event listeners on unmounted React components kept Socket.io connections alive long after the user navigated away. The fix was disciplined cleanup in every \`useEffect\` that registered a socket listener.

## The pattern that actually worked

Treat every socket event handler as something that *will* fire after the component using it is gone, and write the cleanup first, not as an afterthought.`,
      coverImage: '',
      tags: ['Socket.io', 'Real-time'],
      status: 'published',
      readTime: 10,
      views: 97,
      publishedAt: new Date('2025-06-11T10:00:00Z'),
    },
    {
      title: 'SADC AI Readiness Index: Methodology and Preliminary Results',
      category: 'Research',
      summary: 'How we scored 16 nations across five policy dimensions, and what the numbers reveal.',
      content: `Comparative policy research lives or dies on methodology. Here's how the SADC AI Readiness Index was built.

## Scoring dimensions

Five dimensions: infrastructure, regulation, education, investment, and civil society engagement. Each scored 0–20, summing to a 0–100 composite.

## Data sources

Public policy documents, World Bank infrastructure indices, and structured interviews with policy officials across eight of the sixteen member states.

## Preliminary findings

Infrastructure and regulation scores correlate more weakly than expected — several nations have advanced regulatory frameworks well ahead of the infrastructure needed to enforce them.`,
      coverImage: '',
      tags: ['Research', 'SADC', 'Policy'],
      status: 'published',
      readTime: 15,
      views: 88,
      publishedAt: new Date('2025-05-07T10:00:00Z'),
    },
    {
      title: 'Why I Chose MongoDB Over PostgreSQL for SSFWS',
      category: 'Development',
      summary: 'Schema flexibility, embedded documents, and the real trade-offs at institutional scale.',
      content: `The database decision for SSFWS came down to how welfare reports nest naturally as documents rather than rows.

## The shape of the data

A welfare report has a variable, nested structure — student details, incident description, an array of follow-up actions, attached files. Forcing this into normalized relational tables meant either excessive joins or sparse nullable columns.

## The trade-off accepted

MongoDB's flexibility comes at the cost of weaker cross-document consistency guarantees. For SSFWS, where most operations are document-scoped (read/update one report, not join across many), this trade was worth making.`,
      coverImage: '',
      tags: ['MongoDB', 'Database'],
      status: 'published',
      readTime: 8,
      views: 64,
      publishedAt: new Date('2025-04-20T10:00:00Z'),
    },
    {
      title: 'Prompt Engineering for Institutional AI',
      category: 'Technology',
      summary: 'Designing prompts that survive contact with real, messy institutional data.',
      content: `Draft in progress — notes on what's working so far with the LecturePulse AI evaluation layer.

## Early observations

Structured output formatting matters more than prompt cleverness. Forcing the model to return a fixed JSON schema eliminated most of the parsing failures I was seeing with free-text responses.`,
      coverImage: '',
      tags: ['AI', 'Prompt Engineering'],
      status: 'draft',
      readTime: 6,
      views: 0,
      publishedAt: null,
    },
  ];

  for (const p of posts) {
    let slug = slugify(p.title);
    const existing = await Post.findOne({ slug });
    if (existing) slug = `${slug}-${Date.now().toString(36)}`;
    await Post.create({ ...p, slug, author: authorId });
  }

  console.log(`  ✅ ${posts.length} posts seeded (6 published, 1 draft)`);
}

async function seedProjects() {
  const count = await Project.countDocuments();
  if (count > 0) {
    console.log(`  ⏭  ${count} project(s) already exist — skipping`);
    return;
  }

  const projects = [
    {
      title: 'AU LecturePulse',
      label: 'Featured · AI Platform',
      icon: '📊',
      description:
        'AI-powered institutional evaluation for Africa University. Students submit evaluations; AI delivers briefings to the DVC. Full MERN + Groq AI.',
      tags: ['React', 'Node.js', 'MongoDB', 'Groq AI'],
      link: '',
      repo: '',
      featured: true,
      order: 0,
      status: 'published',
    },
    {
      title: 'SSFWS — Student Welfare',
      label: 'Live · Production',
      icon: '📝',
      description:
        'MERN welfare system serving 4,000+ students. Real-time chat, multi-role dashboards, WhatsApp integration, anonymous reporting.',
      tags: ['MERN', 'Socket.io', 'Twilio'],
      link: '',
      repo: '',
      featured: false,
      order: 1,
      status: 'published',
    },
    {
      title: 'AI Governance Index · SADC',
      label: 'Research · MSc',
      icon: '🔬',
      description:
        'Comparative research mapping AI policy maturity across 16 SADC states with scored index and policy recommendations.',
      tags: ['Research', 'Python', 'Data viz'],
      link: '',
      repo: '',
      featured: false,
      order: 2,
      status: 'published',
    },
    {
      title: 'Academic Portfolio',
      label: 'Open source',
      icon: '🎓',
      description:
        'This site — bento hero, cinematic slider, real blog reading experience, full CMS dashboard, per-page colour theming.',
      tags: ['React', 'Node.js', 'Tailwind', 'MongoDB'],
      link: '',
      repo: '',
      featured: false,
      order: 3,
      status: 'published',
    },
    {
      title: 'EdTech Policy Brief Generator',
      label: 'Tool · Research',
      icon: '⚖️',
      description: 'LLM-assisted tool for drafting policy briefs from raw academic papers, with structured argument scaffolding.',
      tags: ['Python', 'LLM APIs', 'NLP'],
      link: '',
      repo: '',
      featured: false,
      order: 4,
      status: 'published',
    },
    {
      title: 'ZimTech Directory',
      label: 'Community · Directory',
      icon: '🌐',
      description: 'Open directory of Zimbabwean tech startups, developers, and agencies. Community-curated with search and filtering.',
      tags: ['Next.js', 'Supabase'],
      link: '',
      repo: '',
      featured: false,
      order: 5,
      status: 'draft',
    },
  ];

  for (const p of projects) {
    let slug = slugify(p.title);
    const existing = await Project.findOne({ slug });
    if (existing) slug = `${slug}-${Date.now().toString(36)}`;
    await Project.create({ ...p, slug });
  }

  console.log(`  ✅ ${projects.length} projects seeded (5 published, 1 draft)`);
}

async function seed() {
  try {
    console.log('\n🌱 Seeding database...\n');

    await mongoose.connect(process.env.MONGO_URI, { serverSelectionTimeoutMS: 5000 });
    console.log('✅ Connected to MongoDB\n');

    console.log('1. Admin user');
    const admin = await seedAdminUser();

    console.log('2. Site settings');
    await seedSiteSettings();

    console.log('3. Blog posts');
    await seedPosts(admin._id);

    console.log('4. Projects');
    await seedProjects();

    console.log('\n✅ Seed complete.\n');
    console.log('   Sign in at /signin with:');
    console.log('   test@example.com / Test@123\n');

    await mongoose.disconnect();
  } catch (err) {
    console.error('\n❌ Seed error:', err);
    process.exit(1);
  }
}

seed();
