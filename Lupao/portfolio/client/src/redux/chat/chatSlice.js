import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchChatStats = createAsyncThunk('chat/fetchStats', async (_, { rejectWithValue }) => {
  try {
    const { data } = await axios.get('/api/chat/stats', { withCredentials: true });
    return data.stats;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

export const sendMessage = createAsyncThunk('chat/sendMessage', async (msgData, { rejectWithValue }) => {
  try {
    const { data } = await axios.post('/api/chat/message', msgData, { withCredentials: true });
    return data.message;
  } catch (err) {
    return rejectWithValue(err.response?.data?.message || err.message);
  }
});

const chatSlice = createSlice({
  name: 'chat',
  initialState: { messages: [], stats: null, loading: false, error: null },
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchChatStats.pending, (state) => { state.loading = true; })
      .addCase(fetchChatStats.fulfilled, (state, action) => { state.loading = false; state.stats = action.payload; })
      .addCase(fetchChatStats.rejected, (state, action) => { state.loading = false; state.error = action.payload; })
      .addCase(sendMessage.pending, (state) => { state.loading = true; })
      .addCase(sendMessage.fulfilled, (state, action) => { state.loading = false; state.messages.push(action.payload); })
      .addCase(sendMessage.rejected, (state, action) => { state.loading = false; state.error = action.payload; });
  },
});

export default chatSlice.reducer;
