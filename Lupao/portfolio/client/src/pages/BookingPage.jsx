import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import BookingForm from '../components/BookingForm';
import MyBookingList from '../components/MyBookingList';
import { fetchBookings } from '../redux/booking/bookingSlice';
import { Spinner, Alert } from 'flowbite-react';

export default function BookingPage() {
  const dispatch = useDispatch();
  const { currentUser } = useSelector(state => state.user);
  const { items: bookings, loading, error } = useSelector(state => state.booking);

  useEffect(() => {
    if (currentUser) {
      dispatch(fetchBookings(currentUser._id));
    }
  }, [dispatch, currentUser]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-64">
        <Spinner size="lg" />
        <span className="ml-2">Loading bookings...</span>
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

  return (
    <div className="p-6">
      <BookingForm />
      <MyBookingList bookings={bookings} />
    </div>
  );
}