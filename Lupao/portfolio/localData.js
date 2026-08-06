// ============================================================
//  LOCAL DATA — complete seed for all pages.
//  Used as fallback when the backend is unreachable (dev without
//  server, static deploy, etc.).
//  All API shapes match the real Express responses exactly so
//  no page code needs to change.
// ============================================================

export const LOCAL_SETTINGS = {
  profile: {
    name: 'Brian Wabwile Lupao',
    title: 'Developer · Researcher · Builder',
    institution: 'Africa University, Mutare, Zimbabwe',
    location: 'Mutare, Zimbabwe',
    email: 'lupaob@africau.edu',
    bio: "I'm a full-stack developer and academic researcher at Africa University in Mutare, Zimbabwe. My work sits at the intersection of software engineering, institutional governance, and technology policy in the African context. I build systems that solve real institutional problems — from student welfare platforms to AI-powered evaluation tools — and write about the broader implications of these technologies across Southern Africa.",
    researchInterests: [
      'AI governance and policy',
      'Digital infrastructure in African higher education',
      'EdTech and institutional intelligence',
      'Open-source software for the Global South',
    ],
    links: {
      linkedin: 'https://linkedin.com/in/brianlupao',
      github: 'https://github.com/brianlupao',
      scholar: 'https://scholar.google.com',
      cv: '#',
    },
    availability: { status: 'open', note: 'Available for new projects — Dec 2025' },
  },
  stats: { papers: 7, projects: 12, articles: 24, years: 4 },
  heroSlides: [
    { theme: 'amber', tag: 'Developer · Researcher · Builder', h1: 'I build things\nfor people\nto <em>see.</em>', sub: 'Full-stack systems, academic research, and writing — built at Africa University, for African institutions.', cta: { label: 'See my work →', path: '/projects' }, cta2: { label: 'Read the blog', path: '/blog' } },
    { theme: 'indigo', tag: 'Featured Project', h1: 'AU\n<em>LecturePulse</em>', sub: 'AI-powered institutional evaluation at Africa University — from student submissions to DVC briefings via Groq AI.', cta: { label: 'View project →', path: '/projects' } },
    { theme: 'green', tag: 'Based in Mutare, Zimbabwe', h1: 'Building\ntechnology\nfor <em>Africa.</em>', sub: 'Software by Africans, for African institutions. Open-source, context-aware, and built to last.', cta: { label: 'About me →', path: '/about' }, cta2: { label: 'Get in touch', path: '/contact' } },
    { theme: 'violet', tag: 'Research · MSc 2025', h1: 'AI Governance\nin Southern\nAfrica', sub: 'Mapping AI policy maturity across 16 SADC states — scored index, data visualisations, policy brief.', cta: { label: 'Read the paper →', path: '/blog' } },
  ],
  techStack: ['⚛️ React', '🟢 Node.js', '🍃 MongoDB', '⚡ Socket.io', '🤖 Groq AI', '📘 TypeScript', '🚀 Express', '🔥 Vite', '🌊 Tailwind', '🐍 Python', '☁️ Render', '▲ Netlify'],
  now: {
    lastUpdated: 'November 2025',
    building: [
      { icon: '📊', title: 'AU LecturePulse', badge: 'Active', badgeColor: 'green', note: 'Finalising AI layer. Deploying to Render + Netlify this week.' },
      { icon: '🎓', title: 'Portfolio v5', badge: 'Active', badgeColor: 'green', note: 'Real blog reading experience, Instrument Serif, full article layout.' },
    ],
    reading: [
      { icon: '📚', title: 'The Alignment Problem', badge: 'Ch. 7', badgeColor: 'amber', note: 'Brian Christian. Dense but crucial for thinking about ML safety.' },
      { icon: '📑', title: 'SADC EdTech Policy Literature', badge: 'Ongoing', badgeColor: 'amber', note: 'Building the literature review for my MSc dissertation.' },
    ],
    learning: [
      { icon: '🤖', title: 'Prompt engineering & LLM APIs', badge: 'Learning', badgeColor: 'blue', note: 'Deep diving Groq, Claude, OpenAI for LecturePulse AI layer.' },
      { icon: '🎨', title: 'Advanced CSS & animation', badge: 'Learning', badgeColor: 'blue', note: 'Committing to understanding this at a deeper level.' },
    ],
    listening: [
      { icon: '🎵', title: 'Highlife & Afrobeats', badge: 'Daily', badgeColor: 'green', note: 'Femi Kuti, Burna Boy, Chimurenga music when I need to think.' },
      { icon: '🎙', title: 'Hard Fork (NYT Tech Podcast)', badge: 'Weekly', badgeColor: 'amber', note: 'Best way to stay across the AI landscape without doomscrolling.' },
    ],
    watching: [
      { icon: '📺', title: 'Person of Interest (rewatch)', badge: 'S3', badgeColor: 'green', note: 'More relevant than ever as a lens on AI surveillance and agency.' },
    ],
    life: [
      { icon: '🏞', title: 'Hiking the Vumba Mountains', badge: null, note: 'Clearing my head on weekends. The forests outside Mutare are remarkable.' },
      { icon: '☕', title: 'Favourite café: Cafe Naipaul, Mutare CBD', badge: null, note: 'Most of this portfolio was written there between 6–8 AM.' },
    ],
  },
  education: [
    { degree: 'MSc Computer Science (in progress)', institution: 'Africa University', period: '2024 – present' },
    { degree: 'BSc Computer Science & Information Systems', institution: 'Africa University', period: '2020 – 2024' },
  ],
  skills: [
    { name: 'Full-stack development (MERN)', level: 92 },
    { name: 'Academic research & writing', level: 88 },
    { name: 'AI/LLM integration', level: 78 },
    { name: 'Data analysis (Python)', level: 75 },
  ],
  interests: ['AI governance', 'EdTech', 'Real-time systems', 'Open source', 'Policy & law', 'Data viz', 'African internet', 'Low-bandwidth UX'],
  publications: [
    { title: 'AI Readiness in Southern African Higher Education: A Comparative Framework', venue: 'ICTD 2025', type: 'Conference paper', status: 'accepted', doi: '' },
    { title: 'Data Infrastructure and Institutional Blindness in African Universities', venue: 'IFIP WG 9.4', type: 'Working paper', status: 'under review', doi: '' },
    { title: 'SSFWS: Designing Welfare Systems for Resource-Constrained Campus Environments', venue: 'AfriCHI 2024', type: 'Poster presentation', status: 'presented', doi: '' },
  ],
  awards: [
    { year: 2024, icon: '🏆', title: 'Best Final Year Project — Faculty of Science', org: 'Africa University' },
    { year: 2024, icon: '🎖', title: 'AU Research Excellence Bursary', org: 'Africa University Postgraduate Office' },
    { year: 2023, icon: '🌍', title: 'AfricaHacks Top 10 Finalist', org: 'Pan-African student hackathon' },
  ],
  experience: [
    { order: 1, period: '2024 – Present', title: 'MSc Researcher & Systems Developer', org: 'Africa University — Mutare, Zimbabwe', description: 'Leading development of AU LecturePulse. Conducting research on AI governance in SADC higher education. Supervising undergraduate capstones.', tags: ['Research', 'Full-stack', 'Lead'] },
    { order: 2, period: '2025', title: 'ICT Attachment', org: 'Africa University ICT Department', description: 'Systems development and ICT support. Applying technical skills in an institutional context while completing BSc attachment requirements.', tags: ['ICT', 'Systems', 'Institutional'] },
    { order: 3, period: '2023 – 2024', title: 'Student Systems Developer', org: 'Africa University IT Department', description: 'Designed and built SSFWS — Student Services Feedback & Welfare System. Real-time chat, role-based dashboards, WhatsApp notifications. Deployed serving 4,000+ students.', tags: ['MERN', 'Socket.io', 'Twilio'] },
    { order: 4, period: '2022 – 2023', title: 'Research Assistant', org: 'Centre for AI & Society Studies — Harare', description: 'Comparative study of AI readiness across Southern African nations. Co-authored two conference papers on digital governance.', tags: ['Research', 'Python', 'Analysis'] },
    { order: 5, period: '2021', title: 'Junior Web Developer (Internship)', org: 'TechZim Labs — Harare', description: 'Built React frontends, participated in code reviews and agile sprint planning. Delivered a customer dashboard feature under a 3-week sprint deadline.', tags: ['React', 'Node.js', 'Agile'] },
  ],
  contact: {
    email: 'lupaob@africau.edu',
    institution: 'Africa University, Mutare',
    linkedin: 'linkedin.com/in/brianlupao',
    responseTime: 'Usually within 48 hours',
    openTo: 'Research partnerships · ICT Consulting · Speaking · Guest writing',
  },
};

export const LOCAL_PROJECTS = [
  { _id: 'p1', icon: '📊', title: 'AU LecturePulse', label: 'Featured · AI Platform', featured: true, status: 'active', description: 'AI-powered institutional evaluation for Africa University. Students submit evaluations; AI delivers briefings to the DVC. Full MERN + Groq AI.', tags: ['React', 'Node.js', 'MongoDB', 'Groq AI'], link: '#', order: 1 },
  { _id: 'p2', icon: '📝', title: 'SSFWS — Student Welfare', label: 'Live · Production', status: 'completed', description: 'MERN welfare system serving 4,000+ students. Real-time chat, multi-role dashboards, WhatsApp integration, anonymous reporting.', tags: ['MERN', 'Socket.io', 'Twilio'], link: '#', order: 2 },
  { _id: 'p3', icon: '🔬', title: 'AI Governance Index · SADC', label: 'Research · MSc', status: 'active', description: 'Comparative research mapping AI policy maturity across 16 SADC states with scored index and policy recommendations.', tags: ['Research', 'Python', 'Data viz'], link: '#', order: 3 },
  { _id: 'p4', icon: '🎓', title: 'Academic Portfolio v5', label: 'Open source', status: 'active', description: 'This site — bento hero, cinematic slider, real blog reading, per-page colour themes, admin CMS dashboard.', tags: ['React', 'Tailwind', 'Express'], link: '#', order: 4 },
  { _id: 'p5', icon: '⚖️', title: 'EdTech Policy Brief Generator', label: 'Tool · Research', status: 'completed', description: 'LLM-assisted tool for drafting policy briefs from raw academic papers, with structured argument scaffolding.', tags: ['Python', 'LLM APIs', 'NLP'], link: '#', order: 5 },
  { _id: 'p6', icon: '🌐', title: 'ZimTech Directory', label: 'Community · Directory', status: 'active', description: 'Open directory of Zimbabwean tech startups, developers, and agencies. Community-curated with search and filtering.', tags: ['Next.js', 'Supabase', 'Open source'], link: '#', order: 6 },
  { _id: 'p7', icon: '🗺', title: 'SADC Policy Map', label: 'Research tool', status: 'completed', description: 'Interactive SVG map visualising AI regulation maturity scores across 16 SADC member states.', tags: ['Python', 'SVG', 'D3.js'], link: '#', order: 7 },
  { _id: 'p8', icon: '📬', title: 'AU WhatsApp Alert System', label: 'Automation · Internal', status: 'completed', description: 'Twilio-powered notification pipeline that alerts students about deadlines and campus emergencies.', tags: ['Node.js', 'Twilio', 'Webhooks'], link: '#', order: 8 },
];

const BODY_GOVERNANCE = [
  { type: 'paragraph', children: [{ text: "When a department head at a mid-sized Southern African university wants to know whether a policy change improved student outcomes, the answer often comes not from a dashboard, not from a structured report, but from a phone call with a colleague, a stack of printouts from a legacy system, or — worse — a best guess." }] },
  { type: 'paragraph', children: [{ text: "This isn't a failure of intelligence or effort. It is a structural problem: most African universities lack the data infrastructure to answer institutional questions with institutional data. And the consequences — for students, faculty, administrators, and national policy makers — are significant and underexamined." }] },
  { type: 'heading', level: 2, children: [{ text: 'What we mean by "data blindness"' }] },
  { type: 'paragraph', children: [{ text: 'The term data blindness as I use it here refers not to a total absence of data, but to the conditions that prevent available data from being used in institutional decisions. Three conditions define it: Fragmentation — data exists in disconnected silos with no integration layer. Inaccessibility — the data is locked in formats or legacy platforms that make retrieval costly. Latency — by the time data is available, the decision it was meant to inform has already been made.' }] },
  { type: 'blockquote', children: [{ text: "The problem isn't that African universities don't generate data. They generate enormous amounts of it. The problem is that the data never becomes information." }] },
  { type: 'heading', level: 2, children: [{ text: 'The institutional cost' }] },
  { type: 'paragraph', children: [{ text: 'The costs of data blindness are rarely counted, which is itself a symptom of the problem. Without real-time data on student load, facility utilisation, or teaching hours, budget cycles rely on projections from the previous year. In a context where student populations change faster than annual cycles, this produces systematic misallocation.' }] },
  { type: 'heading', level: 2, children: [{ text: 'What good looks like' }] },
  { type: 'paragraph', children: [{ text: 'Several institutions — mostly in East Africa and South Africa — have made meaningful progress on data infrastructure. They treat integration as a first-order problem, not an afterthought. They design for the actual decision-makers, not for IT administrators. They build for low-bandwidth environments, because real-world African institutional networks are not the networks that enterprise software assumes.' }] },
  { type: 'paragraph', children: [{ text: 'The Digital Governance Gap is not inevitable. It is a consequence of design choices — about what systems to build, who to build them for, and what problems to treat as first-order. Making different choices, and building the tools that institutional Africa actually needs, is the work.' }] },
];

export const LOCAL_POSTS = [
  { _id: 'post-1', title: 'The Digital Governance Gap: Why African Universities Are Still Making Decisions Blind', slug: 'digital-governance-gap', category: 'Research', publishedAt: '2025-10-15T00:00:00Z', readTime: 8, wordCount: 2140, tags: ['AI', 'Governance', 'Africa'], featured: true, status: 'published', views: 342, likes: 41, summary: 'Data infrastructure disparities are shaping institutional decision-making across Southern African higher education — and the consequences for students, faculty, and administrators are more serious than most policy frameworks acknowledge.', body: BODY_GOVERNANCE },
  { _id: 'post-2', title: 'Building a MERN App That Actually Scales: Lessons From AU LecturePulse', slug: 'mern-scale-lecturepulse', category: 'Development', publishedAt: '2025-09-03T00:00:00Z', readTime: 12, tags: ['MERN', 'Architecture'], featured: false, status: 'published', views: 218, likes: 27, summary: 'Six months of building, breaking, and rebuilding — the architectural decisions that mattered most.', body: [{ type: 'paragraph', children: [{ text: 'Six months ago, AU LecturePulse was a single Express server with a handful of routes and a MongoDB collection that did everything. Today it serves real-time evaluation data to multiple faculties, runs an AI summarisation layer, and has not gone down in production once this semester.' }] }, { type: 'heading', level: 2, children: [{ text: 'Separate your read and write paths early' }] }, { type: 'paragraph', children: [{ text: 'The biggest structural change was splitting evaluation submission from briefing generation. Early on these shared the same route handlers and the same MongoDB queries, which meant a slow AI call could block a student trying to submit a routine evaluation. Separating these into distinct services fixed most latency complaints overnight.' }] }, { type: 'heading', level: 2, children: [{ text: 'MongoDB schema design is not optional' }] }, { type: 'paragraph', children: [{ text: 'MERN tutorials often treat MongoDB as schema-less, which is technically true and practically misleading. We learned to design evaluation documents around how they\'d be queried for briefings, not how they were naturally produced. A denormalised aggregation layer, updated on write, made briefing generation an order of magnitude faster.' }] }, { type: 'heading', level: 2, children: [{ text: "What I'd do differently" }] }, { type: 'paragraph', children: [{ text: "If I were starting again, I'd write the aggregation schema before the submission schema, and I'd add structured logging from day one instead of bolting it on after the first production incident." }] }] },
  { _id: 'post-3', title: 'What Nobody Tells You About Academic Writing Until You Submit Your First Paper', slug: 'academic-writing-first-paper', category: 'Academia', publishedAt: '2025-08-18T00:00:00Z', readTime: 6, tags: ['Writing', 'Research'], status: 'published', views: 134, likes: 19, summary: 'Peer review, publishing, and structuring arguments that reviewers actually engage with.', body: [{ type: 'paragraph', children: [{ text: 'My first submission came back with three pages of reviewer comments, and my first reaction was that the reviewers had misunderstood the paper. My second, more useful reaction — a few days later — was that if three independent readers misunderstood the same thing, the paper had not said what I thought it said.' }] }, { type: 'heading', level: 2, children: [{ text: 'Your abstract is doing more work than you think' }] }, { type: 'paragraph', children: [{ text: "Reviewers often decide their orientation toward a paper within the abstract and introduction. If your contribution isn't stated in plain terms by the end of the first paragraph, you're asking reviewers to extract your argument from the body of the paper themselves." }] }, { type: 'heading', level: 2, children: [{ text: 'Structure is an argument, not a formality' }] }, { type: 'paragraph', children: [{ text: 'The IMRaD structure is not bureaucratic — each section is answering a specific question a skeptical reader has. Introduction: why should I care? Methods: can I trust how you got this? Results: what did you actually find? Discussion: so what?' }] }] },
  { _id: 'post-4', title: 'AI Is Not Coming for African Developers — But Indifference Might Be', slug: 'ai-african-developers', category: 'Opinion', publishedAt: '2025-07-29T00:00:00Z', readTime: 7, tags: ['AI', 'Africa'], status: 'published', views: 156, likes: 38, summary: 'Why the displacement narrative misses who actually gets left out of the tools being built.', body: [{ type: 'paragraph', children: [{ text: 'Every few months a new wave of "AI will replace developers" commentary circulates, and every time, the conversation is implicitly about a specific kind of developer — one working in a market with abundant venture funding, mature tooling, and English-first documentation as the default. That is not the developer I see most days.' }] }, { type: 'heading', level: 2, children: [{ text: "The real risk isn't replacement — it's exclusion from the tooling itself" }] }, { type: 'paragraph', children: [{ text: 'AI coding assistants are trained predominantly on codebases and documentation from contexts that do not resemble most African institutional software. When I have used these tools for low-bandwidth-aware design patterns, the suggestions are frequently confident and wrong.' }] }, { type: 'heading', level: 2, children: [{ text: 'Indifference compounds' }] }, { type: 'paragraph', children: [{ text: "The deeper risk is not that AI tools will be actively hostile to African developers — it's that they'll be quietly indifferent, and that indifference will compound. If AI-assisted development becomes the default productivity multiplier, and that multiplier works less well for the problems African developers actually face, the productivity gap widens rather than narrows." }] }] },
  { _id: 'post-5', title: "Socket.io in Production: What the Tutorials Don't Warn You About", slug: 'socketio-production', category: 'Technology', publishedAt: '2025-06-11T00:00:00Z', readTime: 10, tags: ['Socket.io', 'Real-time'], status: 'published', views: 97, likes: 14, summary: 'Room management, reconnection logic, and memory leaks — patterns I wish I knew from the start.', body: [{ type: 'paragraph', children: [{ text: 'Socket.io tutorials get you to "hello world" in about ten minutes, and that ten minutes is almost entirely unrepresentative of running it in production with thousands of concurrent connections across an unreliable campus network.' }] }, { type: 'heading', level: 2, children: [{ text: 'Rooms are not optional architecture' }] }, { type: 'paragraph', children: [{ text: 'Broadcasting to every connected client does not scale past a few hundred users. Every meaningful real-time feature in SSFWS is scoped to a room, and every room join is paired with an explicit leave on disconnect.' }] }, { type: 'heading', level: 2, children: [{ text: 'Memory leaks hide in event listeners' }] }, { type: 'paragraph', children: [{ text: 'Our staging server\'s memory crept upward for weeks before we traced it to socket event listeners attached on component mount in React but never removed on unmount. The fix was a single cleanup function, but finding it took longer than building the original feature.' }] }] },
  { _id: 'post-6', title: 'SADC AI Readiness Index: Methodology and Preliminary Results', slug: 'sadc-ai-readiness-index', category: 'Research', publishedAt: '2025-05-07T00:00:00Z', readTime: 15, tags: ['Research', 'SADC', 'AI Policy'], status: 'published', views: 88, likes: 12, summary: 'How we scored 16 nations across five policy dimensions, and what the numbers reveal.', body: [{ type: 'paragraph', children: [{ text: 'The SADC AI Readiness Index scores all 16 Southern African Development Community member states across five policy dimensions: existence of a national AI strategy, data protection legislation, digital infrastructure investment, AI-related education and research capacity, and institutional coordination mechanisms.' }] }, { type: 'heading', level: 2, children: [{ text: 'Why five dimensions' }] }, { type: 'paragraph', children: [{ text: 'Existing global AI readiness indices tend to weight infrastructure and economic indicators heavily, which produces rankings that correlate closely with GDP and tell us little about policy maturity specifically. Our index isolates governance and policy signals, independent of raw economic indicators.' }] }, { type: 'heading', level: 2, children: [{ text: 'Preliminary findings' }] }, { type: 'paragraph', children: [{ text: 'Early results show a wide spread: a handful of states have formal AI strategies and active data protection authorities, while the majority have neither, despite often having reasonably developed digital infrastructure.' }] }] },
  { _id: 'post-7', title: 'Why I Chose MongoDB Over PostgreSQL for SSFWS', slug: 'mongodb-vs-postgresql-ssfws', category: 'Development', publishedAt: '2025-04-20T00:00:00Z', readTime: 8, tags: ['MongoDB', 'Databases'], status: 'published', views: 76, likes: 9, summary: 'Schema flexibility, embedded documents, and the real trade-offs at institutional scale.', body: [{ type: 'paragraph', children: [{ text: 'Every time I mention SSFWS runs on MongoDB, someone asks why not Postgres — usually with the implication that the answer is "because MongoDB is easier to start with." That is true, but it is not the reason that mattered.' }] }, { type: 'heading', level: 2, children: [{ text: 'Welfare cases are documents, not rows' }] }, { type: 'paragraph', children: [{ text: 'A student welfare case accumulates a variable, evolving set of fields over its lifetime — initial report, follow-up notes from different staff roles, attached evidence references, status changes. Modelling it as a single evolving document matched the actual shape of the data far better than a sprawling set of join tables.' }] }] },
  { _id: 'post-8', title: 'Why Open Source Matters More in the Global South', slug: 'open-source-global-south', category: 'Opinion', publishedAt: '2025-03-12T00:00:00Z', readTime: 5, tags: ['Open Source', 'Africa'], status: 'published', views: 61, likes: 11, summary: 'Software by Africans, for African institutions, with the source available for the next person to build on.', body: [{ type: 'paragraph', children: [{ text: 'When SSFWS was built, there was no existing open-source welfare platform designed for the specific constraints of a Zimbabwean university — intermittent connectivity, WhatsApp as the dominant communication channel, multiple official languages. We built it from scratch, which took longer than it should have.' }] }, { type: 'heading', level: 2, children: [{ text: 'Context is the hard part, not the code' }] }, { type: 'paragraph', children: [{ text: 'What is scarce is software whose defaults already match African institutional realities. Open-sourcing projects built inside those constraints transfers the contextual knowledge, not just the code.' }] }] },
  { _id: 'post-9', title: 'JWT vs Sessions: The Auth Decision That Surprised Me', slug: 'jwt-vs-sessions', category: 'Technology', publishedAt: '2025-02-18T00:00:00Z', readTime: 9, tags: ['Auth', 'Security'], status: 'published', views: 94, likes: 8, summary: 'The auth decision that quietly shapes everything downstream.', body: [{ type: 'paragraph', children: [{ text: 'I started SSFWS with JWTs stored in localStorage, because that is what most MERN tutorials default to. By the time the system had multiple roles, real-time socket connections, and a WhatsApp integration that needed to trigger authenticated actions server-side, I had switched to server-side sessions.' }] }, { type: 'heading', level: 2, children: [{ text: 'Revocation is the deciding factor' }] }, { type: 'paragraph', children: [{ text: 'JWTs are stateless by design. When a welfare officer\'s access needs to be revoked immediately, a stateless JWT remains valid until it expires, full stop. Server-side sessions can be invalidated the moment a database row changes.' }] }] },
  { _id: 'post-10', title: 'Getting Your Research Published in an African Journal: A Practical Guide', slug: 'publish-african-journal', category: 'Academia', publishedAt: '2025-01-05T00:00:00Z', readTime: 11, tags: ['Publishing', 'Academia'], status: 'published', views: 70, likes: 10, summary: 'Navigating submission, review timelines, and finding journals that take African-context research seriously.', body: [{ type: 'paragraph', children: [{ text: 'African-context research often faces a quiet pressure to publish in journals indexed primarily by reviewers and audiences outside the continent.' }] }, { type: 'heading', level: 2, children: [{ text: 'Finding journals that take your context seriously' }] }, { type: 'paragraph', children: [{ text: 'Look for journals with active editorial boards based at African institutions, a track record of publishing methodologically rigorous work on local contexts, and realistic turnaround times — check recent issues for the gap between submission and publication dates.' }] }] },
  { _id: 'post-11', title: 'Render vs Railway vs Fly.io: Hosting a MERN App on a Student Budget', slug: 'render-railway-flyio-mern', category: 'Technology', publishedAt: '2024-12-14T00:00:00Z', readTime: 7, tags: ['Hosting', 'DevOps'], status: 'published', views: 52, likes: 7, summary: "Free-tier limits, cold starts, and what actually matters when you're paying out of pocket.", body: [{ type: 'paragraph', children: [{ text: 'SSFWS and AU LecturePulse have both run on free or near-free hosting tiers throughout their development, which means the usual hosting comparisons mostly miss the constraints that actually matter on a student budget.' }] }, { type: 'heading', level: 2, children: [{ text: 'Cold starts are the real cost, not price' }] }, { type: 'paragraph', children: [{ text: 'Free-tier services on Render and Railway both spin down after inactivity. For a real-time welfare alert that needs to fire immediately, a cold-start delay is a genuine problem. For student-maintained projects, optimise for "can the next person deploy this without me" before optimising for performance.' }] }] },
  { _id: 'post-12', title: 'How to Write a Literature Review That Actually Builds an Argument', slug: 'literature-review-argument', category: 'Research', publishedAt: '2024-11-29T00:00:00Z', readTime: 13, tags: ['Research', 'Writing'], status: 'published', views: 63, likes: 9, summary: "Moving from 'here's what everyone has said' to 'here's the gap, and here's why it matters.'", body: [{ type: 'paragraph', children: [{ text: 'The most common literature review structure — summarise paper A, then paper B, then paper C — produces a document that reads like an annotated bibliography with transitions. It is comprehensive, and it is almost useless as an argument.' }] }, { type: 'heading', level: 2, children: [{ text: 'Organise by claim, not by source' }] }, { type: 'paragraph', children: [{ text: 'A literature review that builds an argument is organised around the claims and debates in a field — what is contested, what is settled, what has been assumed but never tested — with sources cited as evidence for those claims.' }] }, { type: 'heading', level: 2, children: [{ text: 'The gap is the destination' }] }, { type: 'paragraph', children: [{ text: 'Every paragraph of a well-structured literature review should be moving toward a gap — something the existing literature has not addressed, has addressed inadequately, or has addressed in contexts that do not transfer to yours.' }] }] },
  { _id: 'post-13', title: "Designing for Intermittent Connectivity: Lessons from SSFWS", slug: 'intermittent-connectivity-ssfws', category: 'Development', publishedAt: '2024-10-30T00:00:00Z', readTime: 8, tags: ['UX', 'Offline-first'], status: 'published', views: 58, likes: 13, summary: "What changes when you assume the network will fail, rather than hoping it won't.", body: [{ type: 'paragraph', children: [{ text: 'Most frontend frameworks assume a network request either succeeds quickly or the user sees an error. On campus networks with frequent brief outages, that assumption produces an app that feels broken dozens of times a day, even when nothing is actually wrong.' }] }, { type: 'heading', level: 2, children: [{ text: 'Optimistic UI, with honest fallbacks' }] }, { type: 'paragraph', children: [{ text: 'For actions like sending a chat message or submitting a welfare report, SSFWS shows the action as complete immediately — optimistic UI — while the actual request retries in the background.' }] }, { type: 'heading', level: 2, children: [{ text: "Queue, don't discard" }] }, { type: 'paragraph', children: [{ text: 'Actions taken while offline are queued locally and flushed when connectivity returns, rather than failing outright. This matters most for the welfare reporting flow — a student reporting a concern should not lose that report because their connection dropped mid-submission.' }] }] },
];

// ─── Convert block body array → markdown string ───────────
function bodyToMarkdown(body) {
  if (!body) return '';
  return body.map((block) => {
    const text = (block.children || []).map((c) => c.text || '').join('');
    if (block.type === 'heading') {
      return `${'#'.repeat(block.level || 2)} ${text}`;
    }
    if (block.type === 'blockquote') {
      return `> ${text}`;
    }
    return text;
  }).join('\n\n');
}

// Attach .content (markdown) to every post
LOCAL_POSTS.forEach((p) => {
  if (!p.content) p.content = bodyToMarkdown(p.body);
  if (!p.summary && p.body) {
    const first = p.body.find((b) => b.type === 'paragraph');
    p.summary = first ? (first.children || []).map((c) => c.text).join('').slice(0, 200) + '…' : '';
  }
});
