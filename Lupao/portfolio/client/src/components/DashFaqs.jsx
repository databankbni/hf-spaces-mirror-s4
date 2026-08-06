import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

const emptyFaq = { question: '', answer: '', category: 'General', order: 0 };

export default function DashFaqs() {
  const [items, setItems] = useState([]);
  const [form, setForm] = useState(emptyFaq);
  const load = () => api.get('/faq').then(({ data }) => setItems(data.faqs || [])).catch(() => toast.error('Failed to load FAQs'));
  useEffect(() => { load(); }, []);
  const create = async (event) => { event.preventDefault(); await api.post('/faq', form); setForm(emptyFaq); toast.success('FAQ added'); load(); };
  const remove = async (id) => { await api.delete(`/faq/${id}`); toast.success('FAQ deleted'); load(); };
  return <section className="dashboard-panel"><div className="dashboard-panel-head"><div><p>Support content</p><h2>FAQs</h2></div></div><form onSubmit={create} className="dashboard-form-grid"><input value={form.question} onChange={(e)=>setForm({...form, question:e.target.value})} placeholder="Question" required/><input value={form.category} onChange={(e)=>setForm({...form, category:e.target.value})} placeholder="Category"/><textarea value={form.answer} onChange={(e)=>setForm({...form, answer:e.target.value})} placeholder="Answer" required/><button type="submit">Add FAQ</button></form><div className="dashboard-list">{items.map((item)=><article key={item._id} className="dashboard-list-card"><div><strong>{item.question}</strong><span>{item.category}</span><p>{item.answer}</p></div><div className="dashboard-row-actions"><button onClick={()=>remove(item._id)}>Delete</button></div></article>)}</div></section>;
}
