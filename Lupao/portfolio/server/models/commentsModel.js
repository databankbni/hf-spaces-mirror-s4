const mongoose = require('mongoose');

const commentsSchema = mongoose.Schema(
  {
    post: {
      type: mongoose.Schema.Types.ObjectId,
      ref: 'Post',
      required: true,
      index: true,
    },
    author: {
      type: String,
      required: [true, 'Name is required'],
      trim: true,
      maxLength: 80,
    },
    email: {
      type: String,
      trim: true,
      lowercase: true,
      default: '',
    },
    text: {
      type: String,
      required: [true, 'Comment text is required'],
      trim: true,
      maxLength: 1000,
    },
    status: {
      type: String,
      enum: ['pending', 'approved'],
      default: 'pending',
      index: true,
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model('Comment', commentsSchema);
