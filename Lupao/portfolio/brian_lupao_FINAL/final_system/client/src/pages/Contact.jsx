// ═════════════════════════════════════════════════════════════════

import { useState, useEffect, useRef } from 'react';
import emailjs from '@emailjs/browser';
import toast from 'react-hot-toast';
import api from '../api/axios';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';

/*
 * EmailJS sends the message directly to your inbox (set VITE_EMAILJS_*
 * in .env — see README). The same submit ALSO creates a Booking record
 * via /api/bookings so it shows up in the dashboard's Bookings tab,
 * with the requested date defaulting to "now" if the form doesn't ask
 * for a specific date.
 */

const EMAILJS_SERVICE_ID = import.meta.env.VITE_EMAILJS_SERVICE_ID;
const EMAILJS_TEMPLATE_ID = import.meta.env.VITE_EMAILJS_TEMPLATE_ID;
const EMAILJS_PUBLIC_KEY = import.meta.env.VITE_EMAILJS_PUBLIC_KEY;

export default function Contact() {
  usePageTheme('contact');
  const containerRef = useRef(null);
  const formRef = useRef(null);

  const [settings, setSettings] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({ name: '', email: '', subject: '', message: '' });

  useEffect(() => {
    api.get('/site-settings').then(({ data }) => setSettings(data.settings));
  }, []);

  useReveal(containerRef, []);

  const contact = settings?.contact || {};

  const handleChange = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.name || !form.email || !form.message) {
      toast.error('Please fill in your name, email, and message.');
      return;
    }
    setSubmitting(true);

    try {
      // 1. Create a booking record so it appears in the dashboard
      await api
        .post('/bookings', {
          name: form.name,
          email: form.email,
          description: `${form.subject ? `[${form.subject}] ` : ''}${form.message}`,
          date: new Date().toISOString(),
        })
        .catch(() => null); // don't block the email send if this fails

      // 2. Send the actual email via EmailJS, if configured
      if (EMAILJS_SERVICE_ID && EMAILJS_TEMPLATE_ID && EMAILJS_PUBLIC_KEY && formRef.current) {
        await emailjs.sendForm(EMAILJS_SERVICE_ID, EMAILJS_TEMPLATE_ID, formRef.current, EMAILJS_PUBLIC_KEY);
      }

      toast.success('Message sent — thanks!');
      setForm({ name: '', email: '', subject: '', message: '' });
    } catch (err) {
      toast.error('Could not send message. Please try emailing directly.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh', paddingTop: '58px' }}>
      <div className="mx-auto max-w-[820px] px-6 pb-16 pt-14">
        <div className="rv eyebrow">Get in touch</div>
        <h1 className="heading-display rv mb-2.5" style={{ fontSize: 'clamp(2.4rem,4vw,3.8rem)', lineHeight: 0.95 }}>Contact</h1>
        <p className="rv mb-10 text-[14px] leading-[1.75]" style={{ color: 'var(--text2)' }}>
          Open to research collaborations, project discussions, or a good conversation about technology and Africa.
        </p>

        <div className="grid grid-cols-1 gap-12 md:grid-cols-2">
          {/* Form */}
          <form ref={formRef} onSubmit={handleSubmit} className="rv">
            <div className="mb-4">
              <label className="field-label">Your name</label>
              <input name="name" value={form.name} onChange={handleChange} placeholder="Jane Smith" className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Email</label>
              <input name="email" type="email" value={form.email} onChange={handleChange} placeholder="jane@example.com" className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Subject</label>
              <input name="subject" value={form.subject} onChange={handleChange} placeholder="Research collaboration, project, etc." className="input-field" />
            </div>
            <div className="mb-4">
              <label className="field-label">Message</label>
              <textarea name="message" value={form.message} onChange={handleChange} placeholder="What's on your mind?" className="input-field min-h-[105px] resize-y" />
            </div>
            <button type="submit" disabled={submitting} className="w-full rounded-md py-2.5 text-[13.5px] font-bold text-black transition-all disabled:opacity-60" style={{ background: 'var(--accent)' }}>
              {submitting ? 'Sending…' : 'Send message →'}
            </button>
          </form>

          {/* Direct details */}
          <div className="rv">
            <div className="mb-4 font-mono text-[9.5px] uppercase tracking-[0.18em]" style={{ color: 'var(--text3)' }}>Direct contact</div>
            {contact.email && <ContactRow icon="✉️" label="Email" value={contact.email} />}
            {contact.institution && <ContactRow icon="🏛" label="Institution" value={contact.institution} />}
            {contact.linkedin && <ContactRow icon="💼" label="LinkedIn" value={contact.linkedin} />}
            {contact.responseTime && <ContactRow icon="⏱" label="Response time" value={contact.responseTime} last />}

            {contact.collaborationNote && (
              <div className="mt-6 rounded-xl border p-4 text-[13px] leading-[1.7]" style={{ background: 'var(--glow)', borderColor: 'var(--border-a)', color: 'var(--text2)' }}>
                <div className="heading-display mb-1 text-[1rem]" style={{ color: 'var(--accent)' }}>Open to collaboration</div>
                {contact.collaborationNote}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ContactRow({ icon, label, value, last }) {
  return (
    <div className="flex items-center gap-2.5 py-3" style={{ borderBottom: last ? 'none' : '1px solid var(--border)' }}>
      <div className="flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-lg text-[15px]" style={{ background: 'var(--bg1)', border: '1px solid var(--border)' }}>
        {icon}
      </div>
      <div>
        <div className="font-mono text-[10.5px]" style={{ color: 'var(--text3)' }}>{label}</div>
        <div className="text-[13px]" style={{ color: 'var(--text)' }}>{value}</div>
      </div>
    </div>
  );
}
