import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../api/axios';

export default function DashBookings() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = () => api.get('/bookings').then(({ data }) => setItems(data.bookings || [])).catch((err) => toast.error(err.response?.data?.message || 'Failed to load bookings')).finally(() => setLoading(false));
  useEffect(() => { load(); }, []);

  const setStatus = async (id, status) => {
    await api.patch(`/bookings/${id}/status`, { status });
    toast.success('Booking updated');
    load();
  };

  return (
    <section className="dashboard-panel">
      <div className="dashboard-panel-head"><div><p>Requests</p><h2>Bookings</h2></div><button type="button" onClick={load}>Refresh</button></div>
      {loading ? <p>Loading bookings...</p> : <div className="dashboard-list">
        {items.length === 0 && <div className="dashboard-empty">No bookings yet.</div>}
        {items.map((item) => <article key={item._id} className="dashboard-list-card">
          <div><strong>{item.name || item.fullName || item.studentName}</strong><span>{item.email}</span><p>{item.description}</p><small>{new Date(item.date || item.createdAt).toLocaleString()} | {item.status}</small></div>
          <div className="dashboard-row-actions"><button onClick={() => setStatus(item._id, 'approved')}>Approve</button><button onClick={() => setStatus(item._id, 'declined')}>Decline</button></div>
        </article>)}
      </div>}
    </section>
  );
}
