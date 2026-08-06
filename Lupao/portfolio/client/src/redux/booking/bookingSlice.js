import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchBookings = createAsyncThunk('booking/fetchAll', async (userId, { rejectWithValue }) => {
  try {
    const { data } = await axios.get(`/api/bookings/user/${userId}`, { withCredentials: true });
    return data.bookings;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

export const createBooking = createAsyncThunk('booking/create', async (bookingData, { rejectWithValue }) => {
  try {
    const { data } = await axios.post('/api/bookings', bookingData, { withCredentials: true });
    return data.booking;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

const bookingSlice = createSlice({
  name: 'booking',
  initialState: { items: [], loading: false, error: null },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchBookings.pending, (state) => { state.loading = true; })
      .addCase(fetchBookings.fulfilled, (state, action) => { state.loading = false; state.items = action.payload; })
      .addCase(fetchBookings.rejected, (state, action) => { state.loading = false; state.error = action.payload; })
      .addCase(createBooking.pending, (state) => { state.loading = true; })
      .addCase(createBooking.fulfilled, (state, action) => { state.loading = false; state.items.unshift(action.payload); })
      .addCase(createBooking.rejected, (state, action) => { state.loading = false; state.error = action.payload; });
  },
});

export default bookingSlice.reducer;
