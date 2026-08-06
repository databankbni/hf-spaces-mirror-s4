const mongoose = require('mongoose');

const feedbackSchema = mongoose.Schema(
  {
    subject: {
      type: String,
      required: [true, 'Subject is required'],
      trim: true,
      maxLength: 160,
    },
    message: {
      type: String,
      trim: true,
      default: '',
      maxLength: 2000,
    },
    type: {
      type: String,
      enum: ['General feedback', 'Technical issue', 'Collaboration request', 'Welfare / support'],
      default: 'General feedback',
    },
    status: {
      type: String,
      enum: ['in progress', 'resolved'],
      default: 'in progress',
      index: true,
    },
    submittedBy: {
      type: mongoose.Schema.Types.ObjectId,
      ref: 'User',
      default: null,
    },
  },
  { timestamps: true }
);

module.exports = mongoose.model('Feedback', feedbackSchema);
