# ARS Nepal - Complete User Mobile App API Documentation

> All API endpoints for the TikTok-clone mobile application

## Base URL
```
http://localhost:5000/api
```

---

## 1. AUTH APIs 🔐
| Method | Endpoint | Description | Auth | Body |
|--------|----------|-------------|------|------|
| POST | `/auth/register` | Register new user | No | `email, password, username, display_name` |
| POST | `/auth/login` | Login with credentials | No | `email, password` |
| POST | `/auth/refresh` | Refresh access token | Yes | - |
| POST | `/auth/logout` | Logout user | Yes | - |
| GET | `/auth/me` | Get current user | Yes | - |
| POST | `/auth/forgot-password` | Request password reset | No | `email` |
| POST | `/auth/reset-password` | Reset password | No | `token, new_password` |
| GET | `/auth/check-username` | Check username | No | `username` |

---

## 2. USER PROFILE APIs 👤
| Method | Endpoint | Description | Auth | Body |
|--------|----------|-------------|------|------|
| GET | `/users` | List users | No | `page, limit, search` |
| GET | `/users/<user_id>` | Get user by ID | No | - |
| PUT | `/users/me` | Update my profile | Yes | `display_name, bio, website, gender` |
| PUT | `/users/me/avatar` | Update profile picture | Yes | `avatar_url` |
| PUT | `/users/me/cover` | Update cover photo | Yes | `cover_url` |
| GET | `/users/<user_id>/videos` | Get user videos | No | `page, limit` |
| GET | `/users/<user_id>/liked` | Get liked videos | No | `page, limit` |
| GET | `/users/<user_id>/saved` | Get saved videos | Yes | `page, limit` |
| GET | `/users/<user_id>/followers` | Get followers | No | `page, limit` |
| GET | `/users/<user_id>/following` | Get following | No | `page, limit` |
| GET | `/users/search` | Search users | No | `q, page` |
| GET | `/users/suggested` | Suggested users | Yes | - |
| POST | `/users/<user_id>/block` | Block user | Yes | - |
| POST | `/users/<user_id>/unblock` | Unblock user | Yes | - |
| GET | `/users/me/blocked` | Get blocked users | Yes | - |
| POST | `/users/<user_id>/report` | Report user | Yes | `reason, description` |

---

## 3. FOLLOW APIs 👥
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/follow/<user_id>/follow` | Follow user | Yes |
| POST | `/follow/<user_id>/unfollow` | Unfollow user | Yes |
| GET | `/follow/<user_id>/following-status` | Check following | Yes |

---

## 4. VIDEO APIs 🎬
| Method | Endpoint | Description | Auth | Body |
|--------|----------|-------------|------|------|
| GET | `/videos` | Get videos feed | No | `page, limit, type` |
| POST | `/videos` | Upload video | Yes | `title, description, video_url, thumbnail_url, sound_id, duration, is_public, allow_comments, allow_duet` |
| GET | `/videos/<video_id>` | Get video by ID | No | - |
| PUT | `/videos/<video_id>` | Update video | Yes | `title, description, allow_comments, allow_duet` |
| DELETE | `/videos/<video_id>` | Delete video | Yes | - |
| GET | `/videos/trending` | Get trending videos | No | - |
| GET | `/videos/hashtag/<tag>` | Get videos by hashtag | No | - |
| GET | `/videos/sound/<sound_id>` | Get videos by sound | No | - |
| GET | `/videos/nearby` | Get nearby videos | No | `lat, lng, radius` |
| POST | `/videos/<video_id>/report` | Report video | Yes | `reason, description` |

---

## 5. VIDEO INTERACTION APIs 💕
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/videos/<video_id>/like` | Like video | Yes |
| POST | `/videos/<video_id>/unlike` | Unlike video | Yes |
| GET | `/videos/<video_id>/like-status` | Check if liked | Yes |
| POST | `/videos/<video_id>/save` | Save video | Yes |
| POST | `/videos/<video_id>/unsave` | Unsave video | Yes |
| GET | `/videos/<video_id>/save-status` | Check if saved | Yes |
| POST | `/videos/<video_id>/share` | Share video | Yes |
| POST | `/videos/<video_id>/view` | Record view | Yes |
| GET | `/history` | Get watch history | Yes |

---

## 6. COMMENTS APIs 💬
| Method | Endpoint | Description | Auth | Body |
|--------|----------|-------------|------|------|
| GET | `/comments/<video_id>` | Get comments | No | - |
| POST | `/comments/<video_id>` | Post comment | Yes | `text` |
| DELETE | `/comments/<comment_id>` | Delete comment | Yes | - |
| POST | `/comments/<comment_id>/reply` | Reply to comment | Yes | `text` |
| GET | `/comments/<comment_id>/replies` | Get replies | No | - |

---

## 7. HASHTAG APIs #️⃣
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/hashtags/trending` | Get trending hashtags | No |
| GET | `/hashtags/<tag>` | Get hashtag details | No |
| GET | `/hashtags/<tag>/videos` | Get videos by hashtag | No |
| GET | `/hashtags/search` | Search hashtags | No |

---

## 8. SOUND APIs 🎵
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/sounds/trending` | Get trending sounds | No |
| GET | `/sounds/<sound_id>` | Get sound details | No |
| GET | `/sounds/<sound_id>/videos` | Get videos using sound | No |
| GET | `/sounds/search` | Search sounds | No |

---

## 9. SEARCH APIs 🔍
| Method | Endpoint | Description | Auth | Params |
|--------|----------|-------------|------|---------|
| GET | `/search/all` | Search everything | No | `q` |
| GET | `/search/videos` | Search videos only | No | `q` |

---

## 10. NOTIFICATION APIs 🔔
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/notifications` | Get notifications | Yes |
| POST | `/notifications/<notification_id>/read` | Mark as read | Yes |
| POST | `/notifications/read-all` | Mark all as read | Yes |
| GET | `/notifications/unread-count` | Get unread count | Yes |

---

## 11. DISCOVER APIs 🌟
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/discover` | Get discover content | Yes |

---

## 12. ANALYTICS APIs 📊
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/analytics/videos` | Get video analytics | Yes |
| GET | `/analytics/profile` | Get profile analytics | Yes |

---

## 13. SETTINGS APIs ⚙️
| Method | Endpoint | Description | Auth | Body |
|--------|----------|-------------|------|------|
| GET | `/settings` | Get account settings | Yes | - |
| PUT | `/settings/privacy` | Update privacy | Yes | `is_private` |

---

## Headers Required
```
Content-Type: application/json
Authorization: Bearer {access_token}
```

---

## Response Format
```json
{
  "success": true,
  "data": { },
  "message": "Success"
}
```

---

## Total: 70+ API Endpoints ✅