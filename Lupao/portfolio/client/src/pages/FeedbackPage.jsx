import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import FeedbackTracker from '../components/FeedbackTracker';
import { fetchFeedback } from '../redux/feedback/feedbackSlice';
import { Spinner, Alert } from 'flowbite-react';

export default function FeedbackPage() {
  const dispatch = useDispatch();
  const { currentUser } = useSelector(state => state.user);
  const { items: feedback, loading, error } = useSelector(state => state.feedback);

  useEffect(() => {
    if (currentUser) {
      dispatch(fetchFeedback(currentUser._id));
    }
  }, [dispatch, currentUser]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <Spinner size="lg" />
        <span className="ml-2">Loading feedback...</span>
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

  return <FeedbackTracker feedback={feedback} />;
}
