import Comment from '../models/commentsModel.js';

export const getComments = async (req, res, next) => {
  try {
    const { status = 'all', page = 1, limit = 20 } = req.query;
    // Placeholder implementation – return empty list
    const comments = [];
    res.json({ comments, pagination: { page, limit } });
  } catch (err) {
    next(err);
  }
};

export const createComment = async (req, res, next) => {
  try {
    const { post, content } = req.body;
    // Placeholder – simulate creation
    const comment = { _id: Date.now().toString(), post, content, status: 'pending' };
    res.status(201).json({ comment });
  } catch (err) {
    next(err);
  }
};

export const getCommentsByPost = async (req, res, next) => {
  try {
    const { postId } = req.params;
    // Placeholder – return empty array
    const comments = [];
    res.json({ comments });
  } catch (err) {
    next(err);
  }
};

export const approveComment = async (req, res, next) => {
  try {
    const { id } = req.params;
    // Placeholder – simulate approval
    const comment = { _id: id, status: 'approved' };
    res.json({ comment });
  } catch (err) {
    next(err);
  }
};

export const deleteComment = async (req, res, next) => {
  try {
    const { id } = req.params;
    // Placeholder – simulate deletion
    res.json({ message: 'Comment deleted' });
  } catch (err) {
    next(err);
  }
};
