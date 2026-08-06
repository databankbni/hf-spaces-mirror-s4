const fs = require('fs');
const path = require('path');

const appPath = path.join(__dirname, 'client', 'src', 'App.jsx');
let content = fs.readFileSync(appPath, 'utf8');

// 1. Replace PROFILE
const profileStart = content.indexOf('const PROFILE = {');
const profileEnd = content.indexOf('};', profileStart) + 2;

const newProfile = `const PROFILE = {
  name: "Brian Lupao",
  title: "Software Engineer",
  institution: "Africa University, Mutare, Zimbabwe",
  email: "brianlupao@example.com",
  phone: "+263-XXXX",
  origin: "🇿🇼 Zimbabwe",
  avatar: "https://ui-avatars.com/api/?name=Brian+Lupao&background=D4A843&color=000&size=150",
  commits: 1250,
  projectsCount: 15,
  experience: 3,
  tagline: "Building scalable web applications, AI-driven platforms, and secure systems for Africa.",
  bio: "Brian Lupao is a Software Engineer specializing in full-stack development, modern UI/UX design, and AI integration. Currently pursuing his studies at Africa University, he has built several impactful platforms including AcaNexus, MediVital, and a Secure Student Feedback System.",
  qualifications: [
    { degree: "B.Sc.", field: "Computer Science", school: "Africa University, Zimbabwe", year: "Present" },
    { degree: "Cert.", field: "Software Engineering", school: "ALX Africa", year: "2023" }
  ],
  memberships: [
    "Lead Developer, AcaNexus Project",
    "Founder, MediVital Healthcare Platform",
    "Member, Google Developer Student Clubs (GDSC)",
  ],
  socials: {
    github: "https://github.com/brianlupao",
    linkedin: "https://linkedin.com/in/brianlupao",
    portfolio: "https://brianlupao.dev",
  },
};`;

content = content.substring(0, profileStart) + newProfile + content.substring(profileEnd);

// 2. Replace PUBLICATIONS with EXPERIENCE
const pubStart = content.indexOf('const PUBLICATIONS = [');
const pubEnd = content.indexOf('];\n\nconst PROJECTS =', pubStart) + 2;

const newExperience = `const EXPERIENCE = [
  {
    id: 1,
    title: "Lead Full-Stack Developer",
    company: "AcaNexus",
    year: "2023 - Present",
    category: "Software Engineering",
    tags: ["React", "Node.js", "MongoDB", "AI"],
    description: "Architected and developed AcaNexus, an academic collaboration platform for Africa University. Integrated AI-driven personalized learning and unified fragmented academic systems into a single seamless portal.",
  },
  {
    id: 2,
    title: "Software Engineer",
    company: "MediVital",
    year: "2023 - 2024",
    category: "HealthTech",
    tags: ["React", "Express", "Healthcare", "Security"],
    description: "Built MediVital CareSphere, a health technology platform enhancing patient management and medical resource allocation. Implemented robust data security and role-based access control.",
  },
  {
    id: 3,
    title: "Backend Developer",
    company: "Secure Student Feedback System",
    year: "2023",
    category: "Web Development",
    tags: ["Express", "MongoDB", "Auth"],
    description: "Designed and implemented a secure, anonymous feedback system for students to voice concerns and report issues to administration safely.",
  }
];`;

content = content.substring(0, pubStart) + newExperience + content.substring(pubEnd);

// 3. Replace PROJECTS
const projStart = content.indexOf('const PROJECTS = [');
const projEnd = content.indexOf('];\n\nconst POSTS =', projStart) + 2;

const newProjects = `const PROJECTS = [
  {
    id: 1,
    title: "AcaNexus",
    category: "EdTech Platform",
    status: "Active",
    color: "#4A9EFF",
    icon: "🎓",
    tech: ["MERN Stack", "Tailwind CSS", "Redux", "AI Integration"],
    description: "A unified academic nexus designed to replace legacy campus systems with a modern, student-centric portal featuring personalized AI learning pathways.",
    impact: "Used by students at Africa University",
    year: "2024",
  },
  {
    id: 2,
    title: "MediVital",
    category: "HealthTech",
    status: "Completed",
    color: "#2ECC8A",
    icon: "🏥",
    tech: ["React", "Node.js", "Express", "MongoDB"],
    description: "A comprehensive healthcare management system that streamlines patient records, appointment booking, and resource allocation for clinics.",
    impact: "Streamlines clinic operations",
    year: "2023",
  },
  {
    id: 3,
    title: "Secure Student Feedback System",
    category: "Campus Solution",
    status: "Completed",
    color: "#A855F7",
    icon: "🔒",
    tech: ["React", "Security", "JWT", "MongoDB"],
    description: "An anonymous feedback platform allowing students to securely report issues to university administration without fear of retaliation.",
    impact: "Enhanced student welfare communication",
    year: "2023",
  },
  {
    id: 4,
    title: "AttachPro",
    category: "Management System",
    status: "Active",
    color: "#FF8C00",
    icon: "💼",
    tech: ["Web Tech", "Database", "Backend API"],
    description: "An industrial attachment management system that helps universities track student placements, supervisor feedback, and grading.",
    impact: "Automates manual attachment tracking",
    year: "2024",
  }
];`;

content = content.substring(0, projStart) + newProjects + content.substring(projEnd);

// 4. Replace POSTS
const postStart = content.indexOf('const POSTS = [');
const postEnd = content.indexOf('];\n\n// ─── THEME ──', postStart) + 2;

const newPosts = `const POSTS = [
  {
    id: 1,
    date: "April 15, 2026",
    category: "Development",
    categoryColor: "#4A9EFF",
    title: "Building Scalable Systems for Africa University",
    content: "Reflecting on the journey of building AcaNexus and the Secure Student Feedback System. The biggest lesson? Always design with the end-user in mind. Students need platforms that are fast, intuitive, and mobile-friendly.",
    likes: 42,
    comments: 5,
    tags: ["Development", "EdTech", "MERN"],
  },
  {
    id: 2,
    date: "February 20, 2026",
    category: "HealthTech",
    categoryColor: "#2ECC8A",
    title: "Why Healthcare Needs Better Software",
    content: "Working on MediVital taught me how critical data security and user access controls are in healthcare. We implemented strict role-based access to ensure patient privacy while keeping doctors efficient.",
    likes: 38,
    comments: 8,
    tags: ["Healthcare", "Security", "WebDev"],
  }
];`;

content = content.substring(0, postStart) + newPosts + content.substring(postEnd);

// 5. Replace references to PUBLICATIONS with EXPERIENCE
content = content.replace(/Publications/g, 'Experience');
content = content.replace(/PUBLICATIONS/g, 'EXPERIENCE');
content = content.replace(/publications/gi, 'experience'); // catch lowercase
content = content.replace(/pub\./g, 'exp.');

// Fix the stats
content = content.replace(/<StatBadge value=\{PROFILE\.citations\} label="CITATIONS" \/>/, '<StatBadge value={PROFILE.commits} label="COMMITS" />');
content = content.replace(/<StatBadge value=\{PROFILE\.papers \+ "\+"\} label="PAPERS" \/>/, '<StatBadge value={PROFILE.projectsCount + "+"} label="PROJECTS" />');

// Fix contact labels
content = content.replace(/\{ icon: "🎓", label: "Google Scholar", value: "214\+ citations", link: PROFILE\.socials\.scholar \}/, '{ icon: "💻", label: "GitHub", value: "brianlupao", link: PROFILE.socials.github }');
content = content.replace(/\{ icon: "🔬", label: "ResearchGate", value: "View Profile", link: PROFILE\.socials\.researchgate \}/, '{ icon: "🔗", label: "LinkedIn", value: "brianlupao", link: PROFILE.socials.linkedin }');
content = content.replace(/\{ icon: "🌐", label: "University Profile", value: "africau\.edu", link: PROFILE\.socials\.university \}/, '{ icon: "🌐", label: "Portfolio", value: "brianlupao.dev", link: PROFILE.socials.portfolio }');

// Write back
fs.writeFileSync(appPath, content, 'utf8');
console.log('Successfully updated App.jsx for Brian Lupao');
