import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import ChatAnalytics from '../components/ChatAnalytics';
import { fetchChatStats } from '../redux/chat/chatSlice';
import { Spinner, Alert } from 'flowbite-react';

export default function ChatPage() {
  const dispatch = useDispatch();
  const { currentUser } = useSelector(state => state.user);
  const { stats, loading, error } = useSelector(state => state.chat);

  useEffect(() => {
    if (currentUser) {
      dispatch(fetchChatStats());
    }
  }, [dispatch, currentUser]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <Spinner size="lg" />
        <span className="ml-2">Loading chat analytics...</span>
      </div>
    );
  }

  if (error) {
    return (
      <Alert color="failure" className="mb-4">
        {error}
      </Alert>
    );
  }

  return <ChatAnalytics stats={stats} />;
}
