import { useState, useRef } from 'react';
import { Helmet } from 'react-helmet-async';
import usePageTheme from '../hooks/usePageTheme';
import useReveal from '../hooks/useReveal';
import api from '../api/axios';
import BookingForm from '../components/BookingForm';


export default function Contact() {
  usePageTheme('contact');
  const containerRef = useRef(null);
  useReveal(containerRef, []);

  const [formData, setFormData] = useState({ name: '', email: '', message: '' });
  const [status, setStatus] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus('Sending...');
    try {
      await api.post('/contact', formData);
      setStatus('Message sent successfully!');
      setFormData({ name: '', email: '', message: '' });
    } catch (err) {
      console.error(err);
      setStatus('Failed to send. Please try again.');
    }
  };

  return (
    <div ref={containerRef} className="page-enter" style={{ minHeight: '100vh' }}>
      <Helmet>
        <title>Contact – Brian Portfolio</title>
      </Helmet>
      
      <div className="contact-wrap rv">
        <div className="text-center mb-10">
          <div className="cgh-eye justify-center">Get in touch</div>
          <h1 className="cgh-h1">Let's Talk</h1>
          <p className="cgh-sub mx-auto">Open for research collaborations, software development projects, or just a good conversation.</p>
        </div>

        <div className="contact-grid">
          <div>
            <h3 className="font-serif italic text-lg text-[var(--text)] mb-4">Contact Information</h3>
            <div className="ci">
              <div className="ci-ico">✉️</div>
              <div>
                <div className="ci-lbl">EMAIL</div>
                <div className="ci-val">brianlupao@example.com</div>
              </div>
            </div>
            <div className="ci">
              <div className="ci-ico">💼</div>
              <div>
                <div className="ci-lbl">LINKEDIN</div>
                <a href="https://linkedin.com" target="_blank" rel="noreferrer" className="ci-val no-underline hover:text-[var(--accent)]">linkedin.com/in/brianlupao</a>
              </div>
            </div>
            <div className="ci border-none">
              <div className="ci-ico">📍</div>
              <div>
                <div className="ci-lbl">LOCATION</div>
                <div className="ci-val">Mutare, Zimbabwe</div>
              </div>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="surface rounded-xl p-6 border border-[var(--border)]">
            <div className="cf-g">
              <label>NAME</label>
              <input 
                type="text" 
                required 
                value={formData.name}
                onChange={e => setFormData({...formData, name: e.target.value})}
                placeholder="John Doe" 
              />
            </div>
            <div className="cf-g">
              <label>EMAIL</label>
              <input 
                type="email" 
                required 
                value={formData.email}
                onChange={e => setFormData({...formData, email: e.target.value})}
                placeholder="john@example.com" 
              />
            </div>
            <div className="cf-g">
              <label>MESSAGE</label>
              <textarea 
                required 
                value={formData.message}
                onChange={e => setFormData({...formData, message: e.target.value})}
                placeholder="How can I help you?"
              />
            </div>
            <button type="submit" className="cf-submit mt-2" disabled={status === 'Sending...'}>
              {status || 'Send Message'}
            </button>
          </form>
        </div>

        <div className="mt-16">
          <BookingForm />
        </div>
      </div>
    </div>
  );
}
