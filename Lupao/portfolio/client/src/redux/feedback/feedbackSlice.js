import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchFeedback = createAsyncThunk('feedback/fetchAll', async (userId, { rejectWithValue }) => {
  try {
    const { data } = await axios.get(`/api/feedback/user/${userId}`, { withCredentials: true });
    return data.feedback;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

export const createFeedback = createAsyncThunk('feedback/create', async (feedbackData, { rejectWithValue }) => {
  try {
    const { data } = await axios.post('/api/feedback', feedbackData, { withCredentials: true });
    return data.feedback;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

const feedbackSlice = createSlice({
  name: 'feedback',
  initialState: { items: [], loading: false, error: null },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchFeedback.pending, (state) => { state.loading = true; })
      .addCase(fetchFeedback.fulfilled, (state, action) => { state.loading = false; state.items = action.payload; })
      .addCase(fetchFeedback.rejected, (state, action) => { state.loading = false; state.error = action.payload; })
      .addCase(createFeedback.pending, (state) => { state.loading = true; })
      .addCase(createFeedback.fulfilled, (state, action) => { state.loading = false; state.items.unshift(action.payload); })
      .addCase(createFeedback.rejected, (state, action) => { state.loading = false; state.error = action.payload; });
  },
});

export default feedbackSlice.reducer;
