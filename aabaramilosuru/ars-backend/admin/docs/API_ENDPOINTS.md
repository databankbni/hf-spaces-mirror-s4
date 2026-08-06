# ARS Nepal - Complete TikTok-Clone API Documentation

> Production-ready API endpoints for TikTok-level mobile application

---

## 1. AUTH APIs 🔐

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/auth/register` | Register new user | Public | `email, password, username, phone` |
| POST | `/api/auth/login` | Login with email/password | Public | `email, password` |
| POST | `/api/auth/logout` | Logout user | Required | - |
| POST | `/api/auth/forgot-password` | Send reset password email | Public | `email` |
| POST | `/api/auth/reset-password` | Reset password with token | Public | `token, new_password` |
| POST | `/api/auth/verify-email` | Verify email with OTP | Public | `email, otp_code` |
| POST | `/api/auth/verify-phone` | Verify phone with OTP | Public | `phone, otp_code` |
| POST | `/api/auth/refresh-token` | Refresh access token | Required | `refresh_token` |
| POST | `/api/auth/social/google` | Login with Google | Public | `id_token, email, name, avatar` |
| POST | `/api/auth/social/apple` | Login with Apple | Public | `id_token, email, name` |
| DELETE | `/api/auth/account` | Delete account | Required | `password` |
| GET | `/api/auth/check-username` | Check username availability | Public | `query=username` |
| GET | `/api/auth/check-email` | Check email availability | Public | `query=email` |
| GET | `/api/auth/me` | Get current user | Required | - |

---

## 2. USER PROFILE APIs 👤

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/users/me` | Get my profile | Required | - |
| PUT | `/api/users/me` | Update my profile | Required | `username, display_name, bio, website, gender, birthday` |
| PUT | `/api/users/me/avatar` | Update profile picture | Required | `avatar` (file) |
| PUT | `/api/users/me/cover` | Update cover photo | Required | `cover_photo` (file) |
| GET | `/api/users/<username>` | Get user by username | Public | - |
| GET | `/api/users/id/<user_id>` | Get user by ID | Public | - |
| GET | `/api/users/<user_id>/followers` | Get user followers | Public | `page, limit` |
| GET | `/api/users/<user_id>/following` | Get user following | Public | `page, limit` |
| GET | `/api/users/<user_id>/videos` | Get user videos | Public | `page, limit` |
| GET | `/api/users/<user_id>/liked` | Get liked videos | Public | `page, limit` |
| GET | `/api/users/<user_id>/saved` | Get saved videos | Required | `page, limit` |
| GET | `/api/users/search` | Search users | Public | `q, page, limit` |
| GET | `/api/users/suggested` | Suggested users to follow | Required | `page, limit` |
| POST | `/api/users/<user_id>/block` | Block user | Required | - |
| POST | `/api/users/<user_id>/unblock` | Unblock user | Required | - |
| GET | `/api/users/me/blocked` | Get blocked users | Required | `page, limit` |
| POST | `/api/users/<user_id>/report` | Report user | Required | `reason, description` |

---

## 3. FOLLOW SYSTEM APIs 👥

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/users/<user_id>/follow` | Follow user | Required | - |
| POST | `/api/users/<user_id>/unfollow` | Unfollow user | Required | - |
| GET | `/api/users/<user_id>/following-status` | Check if following | Required | - |
| GET | `/api/followers` | Get my followers | Required | `page, limit` |
| GET | `/api/following` | Get my following | Required | `page, limit` |
| GET | `/api/follow-requests` | Get follow requests | Required | `page, limit` |
| POST | `/api/follow-requests/<user_id>/accept` | Accept request | Required | - |
| POST | `/api/follow-requests/<user_id>/reject` | Reject request | Required | - |

---

## 4. VIDEO APIs 🎬

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/videos` | Upload video | Required | `video, thumbnail, caption, sound_id, hashtags, allow_comments, allow_duet` |
| GET | `/api/videos/<video_id>` | Get video by ID | Public | - |
| PUT | `/api/videos/<video_id>` | Update video | Required | `caption, hashtags` |
| DELETE | `/api/videos/<video_id>` | Delete video | Required | - |
| GET | `/api/videos/feed` | Home feed videos | Required | `page, limit, for_you` |
| GET | `/api/videos/following` | Following feed | Required | `page, limit` |
| GET | `/api/videos/trending` | Trending videos | Public | `page, limit` |
| GET | `/api/videos/hashtag/<tag>` | Videos by hashtag | Public | `page, limit` |
| GET | `/api/videos/sound/<sound_id>` | Videos by sound | Public | `page, limit` |
| GET | `/api/videos/nearby` | Nearby videos | Public | `lat, lng, radius, page` |
| GET | `/api/videos/recommended` | Recommended videos | Required | `page, limit` |
| GET | `/api/videos/search` | Search videos | Public | `q, page, limit` |
| POST | `/api/videos/<video_id>/report` | Report video | Required | `reason, description` |
| GET | `/api/videos/<video_id>/download` | Download video | Public | (check settings) |

---

## 5. VIDEO INTERACTION APIs 💕

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/videos/<video_id>/like` | Like video | Required | - |
| POST | `/api/videos/<video_id>/unlike` | Unlike video | Required | - |
| GET | `/api/videos/<video_id>/like-status` | Check if liked | Required | - |
| POST | `/api/videos/<video_id>/save` | Save video | Required | `collection_id` (optional) |
| POST | `/api/videos/<video_id>/unsave` | Unsave video | Required | - |
| GET | `/api/videos/<video_id>/save-status` | Check if saved | Required | - |
| POST | `/api/videos/<video_id>/share` | Share video | Required | - |
| POST | `/api/videos/<video_id>/view` | Record view | Required | `watch_time, duration` |
| GET | `/api/videos/<video_id>/stats` | Get video stats | Public | - |
| GET | `/api/history` | Watch history | Required | `page, limit` |
| DELETE | `/api/history` | Clear watch history | Required | - |

---

## 6. COMMENTS APIs 💬

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/videos/<video_id>/comments` | Get comments | Public | `page, limit` |
| POST | `/api/videos/<video_id>/comments` | Post comment | Required | `text, mention_users` |
| DELETE | `/api/comments/<comment_id>` | Delete comment | Required | - |
| PUT | `/api/comments/<comment_id>` | Edit comment | Required | `text` |
| POST | `/api/comments/<comment_id>/like` | Like comment | Required | - |
| POST | `/api/comments/<comment_id>/unlike` | Unlike comment | Required | - |
| POST | `/api/comments/<comment_id>/reply` | Reply to comment | Required | `text` |
| GET | `/api/comments/<comment_id>/replies` | Get replies | Public | `page, limit` |
| POST | `/api/comments/<comment_id>/report` | Report comment | Required | `reason` |
| POST | `/api/videos/<video_id>/comments/pin` | Pin comment (creator) | Required | `comment_id` |
| DELETE | `/api/videos/<video_id>/comments/unpin` | Unpin comment | Required | - |

---

## 7. HASHTAG APIs #

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/hashtags/trending` | Trending hashtags | Public | `page, limit` |
| GET | `/api/hashtags/<tag>` | Hashtag details | Public | - |
| GET | `/api/hashtags/<tag>/videos` | Videos by hashtag | Public | `page, limit` |
| GET | `/api/hashtags/search` | Search hashtags | Public | `q, page` |
| POST | `/api/hashtags/<tag>/follow` | Follow hashtag | Required | - |
| POST | `/api/hashtags/<tag>/unfollow` | Unfollow hashtag | Required | - |
| GET | `/api/hashtags/following` | Following hashtags | Required | - |

---

## 8. SOUND APIs 🎵

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/sounds/trending` | Trending sounds | Public | `page, limit` |
| GET | `/api/sounds/<sound_id>` | Sound details | Public | - |
| GET | `/api/sounds/<sound_id>/videos` | Videos using sound | Public | `page, limit` |
| GET | `/api/sounds/search` | Search sounds | Public | `q, page` |
| POST | `/api/sounds/<sound_id>/favorite` | Add to favorites | Required | - |
| DELETE | `/api/sounds/<sound_id>/favorite` | Remove from favorites | Required | - |
| GET | `/api/sounds/favorites` | My favorite sounds | Required | `page, limit` |

---

## 9. LIVE STREAMING APIs 📡

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/live/start` | Start live stream | Required | `title, thumbnail, allow_comments, allow_guests` |
| POST | `/api/live/<stream_id>/end` | End live stream | Required | - |
| GET | `/api/live/active` | Active streams | Public | `page, limit` |
| GET | `/api/live/<stream_id>` | Stream details | Public | - |
| POST | `/api/live/<stream_id>/join` | Join stream | Required | - |
| POST | `/api/live/<stream_id>/leave` | Leave stream | Required | - |
| POST | `/api/live/<stream_id>/gift` | Send gift in live | Required | `gift_id` |
| GET | `/api/live/<stream_id>/viewers` | Get viewers | Required | `page, limit` |
| GET | `/api/live/<stream_id>/messages` | Get chat messages | Required | `page` |
| POST | `/api/live/<stream_id>/message` | Send chat message | Required | `message` |
| POST | `/api/live/<stream_id>/ban` | Ban user from chat | Required | `user_id` |

---

## 10. NOTIFICATIONS APIs 🔔

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/notifications` | Get notifications | Required | `page, limit` |
| POST | `/api/notifications/<notif_id>/read` | Mark as read | Required | - |
| POST | `/api/notifications/read-all` | Mark all as read | Required | - |
| GET | `/api/notifications/unread-count` | Unread count | Required | - |
| DELETE | `/api/notifications/<notif_id>` | Delete notification | Required | - |
| GET | `/api/notifications/settings` | Get settings | Required | - |
| PUT | `/api/notifications/settings` | Update settings | Required | `likes, comments, follows, mentions, sounds, live` |

---

## 11. MESSAGING APIs 💬

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/messages/conversations` | Get conversations | Required | `page, limit` |
| GET | `/api/messages/<conversation_id>` | Get messages | Required | `page, limit` |
| POST | `/api/messages/<conversation_id>` | Send message | Required | `text` |
| DELETE | `/api/messages/<message_id>` | Delete message | Required | - |
| POST | `/api/messages/<conversation_id>/read` | Mark as read | Required | - |
| DELETE | `/api/messages/<conversation_id>` | Delete conversation | Required | - |
| POST | `/api/messages/media` | Send media message | Required | `media` (file) |
| GET | `/api/messages/unread-count` | Unread messages | Required | - |

---

## 12. COINS AND GIFTS APIs 🪙

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/coins/balance` | My coin balance | Required | - |
| GET | `/api/coins/packages` | Get packages | Public | - |
| POST | `/api/coins/purchase` | Purchase coins | Required | `package_id, payment_method` |
| POST | `/api/gifts/send` | Send gift to user | Required | `user_id, gift_id` |
| POST | `/api/gifts/send-live` | Send gift in live | Required | `stream_id, gift_id` |
| GET | `/api/gifts/sent` | Gift history sent | Required | `page, limit` |
| GET | `/api/gifts/received` | Gift history received | Required | `page, limit` |
| GET | `/api/gifts` | Available gifts | Public | - |

---

## 13. WITHDRAWAL APIs 💰

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| POST | `/api/withdrawals/request` | Request withdrawal | Required | `amount, method, account_details` |
| GET | `/api/withdrawals/history` | My withdrawals | Required | `page, limit` |
| GET | `/api/withdrawals/<withdrawal_id>` | Withdrawal status | Required | - |
| POST | `/api/withdrawals/<withdrawal_id>/cancel` | Cancel request | Required | - |
| GET | `/api/withdrawals/min-amount` | Min withdrawal | Required | - |
| GET | `/api/withdrawals/rate` | Conversion rate | Required | - |

---

## 14. SEARCH APIs 🔍

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/search/all` | Search everything | Public | `q, page` |
| GET | `/api/search/users` | Search users only | Public | `q, page` |
| GET | `/api/search/videos` | Search videos only | Public | `q, page` |
| GET | `/api/search/hashtags` | Search hashtags only | Public | `q, page` |
| GET | `/api/search/sounds` | Search sounds only | Public | `q, page` |
| GET | `/api/search/recent` | Recent searches | Required | - |
| DELETE | `/api/search/recent` | Clear recent | Required | - |
| GET | `/api/search/trending` | Trending searches | Public | - |

---

## 15. DISCOVER / EXPLORE APIs 🌟

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/discover` | Discover content | Required | `page` |
| GET | `/api/discover/trending` | Trending now | Required | - |
| GET | `/api/discover/featured` | Featured videos | Public | - |
| GET | `/api/discover/creators` | Featured creators | Public | - |
| GET | `/api/discover/category/<category>` | Videos by category | Public | `category, page` |
| GET | `/api/discover/nearby` | Nearby content | Public | `lat, lng, page` |

---

## 16. SETTINGS APIs ⚙️

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/settings` | Account settings | Required | - |
| PUT | `/api/settings/privacy` | Privacy settings | Required | `private_account, allow_duet, allow_stitch` |
| PUT | `/api/settings/notifications` | Notification prefs | Required | `email, push` |
| PUT | `/api/settings/content` | Content prefs | Required | `autoplay, quality` |
| PUT | `/api/settings/password` | Change password | Required | `current_password, new_password` |
| PUT | `/api/settings/email` | Change email | Required | `new_email, password` |
| PUT | `/api/settings/phone` | Change phone | Required | `new_phone, password` |
| POST | `/api/settings/2fa/enable` | Enable 2FA | Required | `method` |
| POST | `/api/settings/2fa/disable` | Disable 2FA | Required | `code` |
| GET | `/api/settings/login-history` | Login history | Required | `page` |
| GET | `/api/settings/sessions` | Active sessions | Required | - |
| POST | `/api/settings/sessions/logout-all` | Logout all devices | Required | - |
| GET | `/api/settings/download-data` | Download my data | Required | - |

---

## 17. ADS APIs (For Users) 📢

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/ads/video-ad` | Get ad between videos | Required | `position` |
| POST | `/api/ads/<ad_id>/impression` | Record impression | Required | - |
| POST | `/api/ads/<ad_id>/click` | Record click | Required | - |
| POST | `/api/ads/<ad_id>/skip` | Record skip | Required | - |

---

## 18. ANALYTICS APIs (For Creators) 📊

| Method | Endpoint | Description | Auth | Body / Params |
|--------|----------|-------------|------|--------------|
| GET | `/api/analytics/videos` | Video analytics | Required | `video_id, period` |
| GET | `/api/analytics/profile` | Profile analytics | Required | `period` |
| GET | `/api/analytics/followers` | Follower growth | Required | `period` |
| GET | `/api/analytics/top-videos` | Top performing videos | Required | `period` |
| GET | `/api/analytics/demographics` | Audience demographics | Required | - |
| GET | `/api/analytics/earnings` | Earnings summary | Required | `period` |

---

## 📡 Base URL

```
Production:  https://api.arsnepal.com/api
Development: http://localhost:5000/api
```

## 🔑 Authentication

```json
Headers:
{
  "Authorization": "Bearer {access_token}",
  "Content-Type": "application/json",
  "X-Device-ID": "device_uuid",
  "X-App-Version": "1.0.0",
  "X-Platform": "ios/android"
}
```

## 📝 Query Parameters

Common pagination and filtering:
```
page=1
limit=20
sort=recent
period=7d, 30d, 90d
```

## ✅ Response Format

```json
{
  "success": true,
  "data": { },
  "message": "Success",
  "pagination": {
    "page": 1,
    "limit": 20,
    "total": 100,
    "has_more": true
  }
}
```