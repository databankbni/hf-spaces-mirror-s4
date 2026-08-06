# ARS Nepal — Signup, Login & Authentication Flow

> **Full end-to-end documentation** of how users register, sign in, and manage authentication across the Flutter mobile app and Flask backend.

---

## Table of Contents

1. [Authentication Architecture](#1-authentication-architecture)
2. [Registration Flow (Email + Password)](#2-registration-flow-email--password)
3. [Login Flow (Email + Password)](#3-login-flow-email--password)
4. [Google Sign-In Flow](#4-google-sign-in-flow)
5. [Username Setup Flow](#5-username-setup-flow)
6. [Token Management & Refresh](#6-token-management--refresh)
7. [Password Reset Flow](#7-password-reset-flow)
8. [Logout Flow](#8-logout-flow)
9. [API Endpoint Reference](#9-api-endpoint-reference)
10. [Data Models](#10-data-models)
11. [State Management](#11-state-management)
12. [File Reference](#12-file-reference)

---

## 1. Authentication Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Flutter Mobile App                           │
│                                                                     │
│  ┌─────────────┐   ┌──────────────┐   ┌─────────────────────────┐  │
│  │ LoginScreen │   │RegisterScreen│   │   AuthService           │  │
│  │ (UI Layer)  │   │  (UI Layer)  │   │   (State + Business)   │  │
│  └──────┬──────┘   └──────┬───────┘   └───────────┬─────────────┘  │
│         │                 │                        │                │
│         └────────┬────────┘                        │                │
│                  │                                  │                │
│         ┌────────▼────────┐               ┌────────▼────────────┐  │
│         │   AuthApi       │               │   ApiService        │  │
│         │   (HTTP Calls)  │◄──────────────┤   (Dio + Intercept) │  │
│         └────────┬────────┘               └─────────────────────┘  │
│                  │                                                 │
└──────────────────┼─────────────────────────────────────────────────┘
                   │  HTTP (Dio)
┌──────────────────┼─────────────────────────────────────────────────┐
│                  ▼                                                 │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    Flask Backend                              │  │
│  │                                                               │  │
│  │  ┌────────────┐   ┌──────────────┐   ┌───────────────────┐  │  │
│  │  │ AuthRoutes  │──▶│ OTP Service  │──▶│  SMTP / Resend    │  │  │
│  │  │ (/api/auth) │   │ (In-Memory)  │   │  Email API        │  │  │
│  │  ├────────────┤   └──────────────┘   └───────────────────┘  │  │
│  │  │ /register  │                                              │  │
│  │  │ /login     │──▶ bcrypt (12 rounds) ───▶ Password Hashing │  │
│  │  │ /google    │                                              │  │
│  │  │ /refresh   │──▶ Flask-JWT-Extended ──▶ JWT Token Gen     │  │
│  │  │ /logout    │                                              │  │
│  │  │ /me        │──▶ Supabase (users table) ──▶ Data Store    │  │
│  │  └────────────┘                                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

**Key Security Principles:**

| Principle | Implementation |
|---|---|
| **Password Storage** | bcrypt with 12 salt rounds — never stored in plaintext |
| **Email Verification** | 6-digit OTP via Resend API / SMTP fallback |
| **JWT Auth** | Flask-JWT-Extended with access + refresh tokens |
| **Token Expiry** | Access: 24h (default), Refresh: 30d |
| **Auto-Refresh** | Dio interceptor retries on 401 with refresh token |
| **Graceful Degradation** | Token refresh failures don't log user out |

---

## 2. Registration Flow (Email + Password)

### 2.1 User Journey

```
┌──────────┐     ┌──────────────┐     ┌──────────┐     ┌──────────────────┐     ┌──────────┐
│  Welcome │────▶│  Register    │────▶│  OTP     │────▶│  Username Setup  │────▶│  Feed    │
│  Screen  │     │  Form        │     │  Verify  │     │  Screen          │     │  Screen  │
└──────────┘     └──────────────┘     └──────────┘     └──────────────────┘     └──────────┘
                       │                   │                    │
                  ┌────▼────┐         ┌────▼────┐         ┌────▼────┐
                  │  Name   │         │  6-digit│         │  @user   │
                  │  Email  │         │  OTP    │         │  check   │
                  │  Pass   │         │  input  │         │  avail.  │
                  │  Confirm│         └─────────┘         │  submit  │
                  └─────────┘                             └─────────┘
```

### 2.2 Step-by-Step: Register Form (RegisterScreen)

**Screen:** `mobile/lib/presentation/auth/register_screen.dart`

**Fields:**
| Field | Type | Validation |
|---|---|---|
| Full Name | Text | Required, non-empty |
| Email | Email | Required, must contain `@` |
| Password | Password (obscured) | Min 8 characters |
| Confirm Password | Password (obscured) | Must match password |

**Validation Rules:**
```dart
// Email validation
if (!v.contains('@')) return 'Enter a valid email';

// Password validation
if (v.length < 8) return 'Password must be at least 8 characters';

// Confirm password
if (v != _passwordController.text) return 'Passwords do not match';
```

**API Call:** User taps "Continue"
```http
POST /api/auth/send-otp
Content-Type: application/json

{
  "email": "user@example.com",
  "display_name": "John Doe"
}
```

**Backend (app_routes.py — `send_registration_otp`):**
1. Validates email format
2. Checks email not already registered in Supabase `users` table
3. Checks OTP resend cooldown (60s)
4. Generates 6-digit OTP, stores in `_otp_cache` (in-memory + `.otp_cache.json` persistence)
5. Sends email via Resend API (fallback: SMTP)
6. Returns `{"success": true, "message": "OTP sent to your email"}`

### 2.3 Step-by-Step: OTP Verification

**Screen transitions to OTP input** — shows email icon + masked email.

**Fields:**
| Field | Type | Validation |
|---|---|---|
| OTP | Numeric (6 digits) | Exactly 6 digits, digits only |

**Features:**
- 60-second resend cooldown with countdown timer
- "Code expires in 2 minutes" message
- Back button to return to register form

**API Call:**
```http
POST /api/auth/verify-otp
Content-Type: application/json

{
  "email": "user@example.com",
  "otp": "482916"
}
```

**Backend (`verify_registration_otp`):**
1. Checks OTP exists in cache
2. Checks expiry (2-minute window)
3. Marks email as verified in `_verified_emails` dict (10-minute window to complete registration)

### 2.4 Step-by-Step: Registration (after OTP verified)

**API Call (automatic after OTP verification):**
```http
POST /api/auth/register
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securePassword123",
  "username": "user_example",
  "display_name": "John Doe"
}
```

**Backend (`register` — detailed logic):**

```
1. Validate required fields (email, password, username)
2. Check email was OTP-verified (verified_emails cache, 10min window)
3. Validate password length ≥ 6
4. Validate username length ≥ 3
5. Check email NOT already in Supabase users table
6. Check username NOT already taken
7. Hash password with bcrypt (12 rounds)
8. Insert into Supabase users table with:
   - id: UUID v4
   - role: "user"
   - is_verified: true (email verified via OTP)
   - language: "ne"
   - coins_balance: 0
9. Create R2 storage folders for user (profile + videos)
10. Generate JWT access_token + refresh_token (identity = user_id)
11. Clear email from verified_emails cache
12. Return tokens + user data
```

**Response:**
```json
{
  "success": true,
  "message": "Registration successful",
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "refreshToken": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "id": "a1b2c3d4-...",
    "email": "user@example.com",
    "username": "user_example",
    "display_name": "John Doe",
    "role": "user",
    "is_verified": true,
    "coins_balance": 0,
    "language": "ne",
    "created_at": "2026-01-15T10:30:00"
  }
}
```

**Client-side (AuthService.register):**
1. Extracts token, refreshToken, userData from response
2. Saves tokens to `SharedPreferences` (`auth_token`, `refresh_token`)
3. Creates `UserModel` from JSON
4. Notifies listeners (AuthService is a ChangeNotifier)
5. Navigates to `UsernameSetupScreen`

---

## 3. Login Flow (Email + Password)

### 3.1 User Journey

```
┌──────────┐     ┌──────────────────┐     ┌──────────┐
│  Welcome │────▶│  Login Form      │────▶│  Feed    │
│  Screen  │     │  (Email + Pass)  │     │  Screen  │
└──────────┘     └────────┬─────────┘     └──────────┘
                          │
                     ┌────▼────┐
                     │  Forgot │
                     │  Pass?  │──▶ ForgotPasswordScreen
                     └─────────┘
```

### 3.2 Step-by-Step

**Screen:** `mobile/lib/presentation/auth/login_screen.dart`

**Fields:**
| Field | Type | Validation |
|---|---|---|
| Email | Email | Required, must contain `@` |
| Password | Password (obscured) | Min 6 characters |

**UI Features:**
- Slide + fade entrance animation (600ms, easeOutCubic)
- Animated gradient logo
- Google Sign-In button
- "Forgot password?" link → `ForgotPasswordScreen`
- "Don't have an account? Sign up" → `RegisterScreen`

**API Call:**
```http
POST /api/auth/login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "securePassword123"
}
```

**Backend (`login` — detailed logic):**

```
1. Parse request — email + password
2. Lookup user by email in Supabase users table
3. If NOT found → 401 "Invalid email or password"
4. If FOUND:
   a. Fetch password_hash from DB
   b. bcrypt.checkpw(provided_password, stored_hash)
   c. If mismatch → 401 "Invalid email or password"
   d. Check is_banned → if true → 403 "Account is suspended"
5. Update last_login timestamp
6. Generate JWT access_token + refresh_token
7. Return tokens + user data (password_hash excluded)
```

**Response:**
```json
{
  "success": true,
  "message": "Login successful",
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "refreshToken": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "id": "a1b2c3d4-...",
    "email": "user@example.com",
    "username": "john_doe",
    "display_name": "John Doe",
    "role": "user",
    "profile_pic": null,
    ...
  }
}
```

**Client-side (AuthService.login):**
1. Handles multiple response formats (standard + admin format)
2. Saves tokens to `SharedPreferences`
3. Creates `UserModel` from JSON
4. Navigates to `AppShell` (main feed)

### 3.3 Token Storage

```dart
// SharedPreferences keys
const _tokenKey = 'auth_token';        // JWT access token
const _refreshTokenKey = 'refresh_token'; // JWT refresh token

// AuthService checks
bool get isLoggedIn => _currentUser != null || ApiService.instance.isAuthenticated;
```

---

## 4. Google Sign-In Flow

### 4.1 Client-Side (LoginScreen + AuthModalWidget)

**Flow:**
```
1. User taps "Continue with Google"
2. GoogleSignIn.signOut() called first (forces account picker)
3. GoogleSignIn.signIn() opens account picker
4. User selects Google account
5. account.authentication gets idToken
6. idToken sent to backend via POST /api/auth/google
```

**API Call:**
```http
POST /api/auth/google
Content-Type: application/json

{
  "id_token": "eyJhbGciOiJSUzI1NiIs..."
}
```

### 4.2 Backend (google_signin)

**Flow:**
```
1. Decode JWT payload from idToken (base64 decode middle segment)
2. Extract: email, sub (Google ID), name, picture
3. Check if email exists in Supabase users table:
   a. EXISTS → login (update last_login, generate tokens)
   b. NOT EXISTS → create new user:
      - username from email prefix (make unique if taken)
      - password_hash: null (Google users have no password)
      - is_verified: true
      - profile_pic: from Google picture URL
      - google_id: stored for future reference
4. Check is_banned → if true → 403
5. Generate JWT tokens
6. Return tokens + user data
```

---

## 5. Username Setup Flow

### 5.1 User Journey

```
Registration Success
        │
        ▼
┌───────────────────────┐
│  UsernameSetupScreen   │
│                        │
│  ┌─────────────────┐   │
│  │  @username_input│   │  ← Real-time validation
│  └─────────────────┘   │
│  ✓ 3-20 characters     │  ← Rule checks
│  ✓ letters, numbers    │
│                        │
│  Suggestions:          │
│  @john_nepal           │  ← Tap to auto-fill
│  @john_2026            │
│                        │
│  [   Continue   ]      │
└────────────────────────┘
        │
        ▼
    AppShell (Feed Screen)
```

### 5.2 Real-time Username Check

**Debounced (600ms) on each keystroke:**

```http
GET /api/auth/check-username?username=john_doe

Response:
{
  "success": true,
  "data": {
    "available": true    // or false if taken
  }
}
```

**Validation Rules:**
- 3-20 characters
- Only letters (a-z, A-Z), numbers (0-9), underscores (_)
- Real-time availability check via API

**Submission:**
```http
POST /api/auth/setup-username
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "username": "john_doe"
}
```

**Backend checks:**
```
1. Validate format (3-20 chars, alphanumeric + underscore only)
2. Check username not taken (by another user)
3. Update username in Supabase users table
```

**On success** → `Navigator.pushReplacementNamed(context, AppRoutes.appShell)`

---

## 6. Token Management & Refresh

### 6.1 Token Lifecycle

```
                 ┌─────────────────────┐
                 │  Login / Register   │
                 └──────────┬──────────┘
                            │
                    ┌───────▼────────┐
                    │  Access Token   │  ← 24h expiry
                    │  Refresh Token  │  ← 30d expiry
                    │  (SharedPrefs)  │
                    └───────┬────────┘
                            │
                   ┌────────▼────────┐
                   │  API Call       │
                   │  (Auth header)  │
                   └────────┬────────┘
                            │
               ┌────────────┴────────────┐
               │                         │
         200 OK (success)           401 (expired)
               │                         │
               │                  ┌───────▼────────┐
               │                  │  Refresh Token │
               │                  │  POST /refresh │
               │                  └───────┬────────┘
               │                          │
               │                 ┌────────┴────────┐
               │                 │                 │
               │          200 (new token)   401 (both expired)
               │                 │                 │
               │           ┌─────▼─────┐           │
               │           │ Retry API │           │
               │           │ call      │           ▼
               │           └───────────┘     (User stays logged in,
               │                              no auto-logout on failure)
               │
         ┌─────▼──────┐
         │  Continue   │
         └────────────┘
```

### 6.2 Auth Interceptor (ApiService._AuthInterceptor)

```dart
class _AuthInterceptor extends Interceptor {
  // On every request: attach Bearer token (except /auth/refresh)
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    options.headers['Authorization'] = 'Bearer ${apiService._token}';
    handler.next(options);
  }

  // On 401 errors: try token refresh
  void onError(DioException err, ErrorInterceptorHandler handler) async {
    if (statusCode == 401 && refreshToken exists && not a refresh call) {
      await apiService.refreshToken();  // Gets new access token
      // Retry original request with new token
      final res = await apiService.dio.fetch(opts);
      handler.resolve(res);
    }
    // If refresh fails: DON'T logout user, just pass the error
    // User remains logged in with existing token
  }
}
```

### 6.3 Refresh API

```http
POST /api/auth/refresh
Authorization: Bearer <refresh_token>

Response:
{
  "success": true,
  "token": "new_access_token...",
  "refreshToken": "new_refresh_token..."
}
```

### 6.4 Initialize on App Start

```dart
// AuthService.initialize() runs at app startup
Future<void> initialize() async {
  await ApiService.instance.loadTokens();  // Load from SharedPreferences
  if (isAuthenticated) {
    try {
      _currentUser = await ApiService.instance.getMe();  // GET /auth/me
    } catch (_) {
      // Don't clear tokens on network error
      // Only clear if we have NO token at all
      if (ApiService.instance.token == null) {
        await ApiService.instance.clearTokens();
      }
    }
  }
}
```

---

## 7. Password Reset Flow

```
┌──────────────────┐
│ ForgotPassword   │
│ Screen           │
│                  │
│ [Email input  ]  │
│                  │
│ [Send Reset Link]│
└────────┬─────────┘
         │
         ▼
POST /api/auth/forgot-password
{
  "email": "user@example.com"
}
         │
         ▼
Response: {"success": true, "message": "Password reset link sent..."}

// In production: sends email with reset token
// Current implementation: stub (returns success message)

// Reset:
POST /api/auth/reset-password
{
  "token": "reset_token...",
  "new_password": "newSecurePass123"
}
```

---

## 8. Logout Flow

```
User taps Logout
        │
        ▼
  AuthService.logout()
        │
        ├── ApiService.instance.logout()
        │       └── POST /api/auth/logout (fire-and-forget, errors ignored)
        │
        └── ApiService.instance.clearTokens()
                ├── SharedPreferences.remove('auth_token')
                ├── SharedPreferences.remove('refresh_token')
                └── _currentUser = null
        │
        ▼
  notifyListeners() → UI redirects to Login Screen
```

---

## 9. API Endpoint Reference

### 9.1 Auth Endpoints (`/api/auth`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/send-otp` | ❌ | Send 6-digit OTP to email |
| POST | `/api/auth/verify-otp` | ❌ | Verify OTP code |
| POST | `/api/auth/register` | ❌ | Register new user (requires OTP verification) |
| POST | `/api/auth/login` | ❌ | Login with email + password |
| POST | `/api/auth/google` | ❌ | Google Sign-In with ID token |
| POST | `/api/auth/refresh` | 🔄 Refresh Token | Refresh JWT access token |
| POST | `/api/auth/logout` | ✅ JWT | Logout (clears server-side state) |
| GET | `/api/auth/me` | ✅ JWT | Get current user profile |
| POST | `/api/auth/change-password` | ✅ JWT | Change password |
| POST | `/api/auth/forgot-password` | ❌ | Request password reset |
| POST | `/api/auth/reset-password` | ❌ | Reset password with token |
| GET | `/api/auth/check-username` | ❌ | Check username availability |
| POST | `/api/auth/setup-username` | ✅ JWT | Set/change username |

### 9.2 Response Format

All endpoints follow a consistent envelope:

```json
// Success
{
  "success": true,
  "message": "...",
  "token": "eyJ...",           // (auth endpoints only)
  "refreshToken": "eyJ...",    // (auth endpoints only)
  "user": { ... },             // (auth endpoints only)
  "data": { ... }              // (where applicable)
}

// Error
{
  "success": false,
  "message": "Error description"
}
```

### 9.3 Error Codes

| HTTP Status | Meaning |
|---|---|
| 200 | Success |
| 201 | Created (registration) |
| 400 | Bad request (validation error) |
| 401 | Unauthorized (invalid credentials or expired token) |
| 403 | Forbidden (banned account) |
| 404 | Not Found |
| 429 | Too Many Requests (OTP cooldown) |
| 500 | Server error |

---

## 10. Data Models

### 10.1 Supabase `users` Table Schema

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key (generated on backend) |
| `email` | TEXT | User email (unique, lowercased) |
| `username` | TEXT | Username (unique) |
| `display_name` | TEXT | Display name |
| `password_hash` | TEXT | bcrypt hash (NULL for Google users) |
| `role` | TEXT | `user` (regular) or `admin` / `super_admin` |
| `is_verified` | BOOLEAN | Email verified (true for OTP + Google) |
| `is_private` | BOOLEAN | Private account flag |
| `is_banned` | BOOLEAN | Account banned flag |
| `google_id` | TEXT | Google user ID (Google sign-in users) |
| `profile_pic` | TEXT | Avatar URL |
| `cover_photo` | TEXT | Cover photo URL |
| `bio` | TEXT | Bio text |
| `coins_balance` | INTEGER | Virtual currency balance |
| `total_earnings` | FLOAT | Total earnings |
| `followers_count` | INTEGER | Cached follower count |
| `following_count` | INTEGER | Cached following count |
| `language` | TEXT | Preferred language (default: `ne`) |
| `last_login` | TIMESTAMP | Last login timestamp |
| `created_at` | TIMESTAMP | Account creation timestamp |
| `updated_at` | TIMESTAMP | Last update timestamp |

### 10.2 Dart Model (UserModel)

Defined in `mobile/lib/models/user_model.dart` — converted from/to JSON using `fromJson`/`toJson`.

```dart
class UserModel {
  final String id;
  final String email;
  final String username;
  final String? displayName;
  final String? profilePic;
  final String? bio;
  final int? followersCount;
  final int? followingCount;
  final int? videosCount;
  final int? likesCount;
  final bool? isVerified;
  final bool? isPrivate;
  final String? language;
  final String? createdAt;
  // ... with copyWith() method for immutable updates
}
```

---

## 11. State Management

### 11.1 AuthService (Singleton + ChangeNotifier)

```dart
class AuthService extends ChangeNotifier {
  static final AuthService _instance = AuthService._internal();
  factory AuthService() => _instance;  // Singleton

  UserModel? _currentUser;
  bool _isLoading = false;
  String? _error;

  UserModel? get currentUser => _currentUser;
  bool get isLoggedIn => _currentUser != null || ApiService.instance.isAuthenticated;
  bool get isLoading => _isLoading;
  String? get error => _error;
}
```

**State transitions:**
```
IDLE ──login()──→ LOADING ────→ SUCCESS (currentUser set)
                              └─→ ERROR (error message set)
IDLE ──register()─→ LOADING ────→ SUCCESS (redirect to UsernameSetup)
                                └─→ ERROR
IDLE ──logout()──→ (tokens cleared, currentUser = null)
IDLE ──initialize()─→ (try to restore session from tokens)
```

### 11.2 App Initialization Flow

```dart
// main.dart — app startup
void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await AppConfig.instance.load();           // Load env.json config
  AuthService();                              // Initialize singleton
  await AuthService().initialize();           // Try restore session
  runApp(const ARSNepalApp());
}

// ARSNepalApp determines initial route based on auth state
initialRoute: AuthService().isLoggedIn
    ? AppRoutes.appShell       // → Feed Screen
    : AppRoutes.loginScreen    // → Login Screen
```

---

## 12. File Reference

### Mobile (Flutter)

| File | Purpose |
|------|---------|
| `mobile/lib/presentation/auth/login_screen.dart` | Login UI — email/password form, Google Sign-In, animations |
| `mobile/lib/presentation/auth/register_screen.dart` | Registration UI — form + OTP screen with cooldown |
| `mobile/lib/presentation/auth/username_setup_screen.dart` | Username selection UI — real-time availability check, suggestions |
| `mobile/lib/presentation/auth/forgot_password_screen.dart` | Password reset UI — email input |
| `mobile/lib/services/auth_service.dart` | Singleton auth state — login, register, Google, logout, username setup |
| `mobile/lib/services/api/auth_api.dart` | HTTP layer — all `/auth/*` API calls via Dio |
| `mobile/lib/services/api_service.dart` | Token management + AuthInterceptor (auto-refresh) |
| `mobile/lib/models/user_model.dart` | User data model (fromJson/toJson/copyWith) |
| `mobile/lib/routes/app_routes.dart` | Route definitions for all auth screens |
| `mobile/lib/config/app_config.dart` | API base URL, Google Web Client ID |
| `mobile/lib/main.dart` | App entry — AuthService initialization, initial route |
| `mobile/lib/widgets/auth_modal_widget.dart` | Auth modal for Google Sign-In from action buttons |
| `mobile/lib/widgets/auth/auth_form_widgets.dart` | Reusable auth form widgets (tab button, input field) |

### Backend (Flask)

| File | Purpose |
|------|---------|
| `backend/routes/user/app_routes.py` | All user API routes — auth, register, login, Google, OTP, refresh |
| `backend/services/otp_service.py` | OTP generation, email sending (Resend API + SMTP fallback), in-memory cache |
| `backend/config/database.py` | Supabase client init, user/video access functions |
| `backend/routes/user/auth.py` | Admin panel auth routes (separate from user auth) |
| `backend/middleware/auth_middleware.py` | JWT middleware for protected routes |

---

> **Last updated:** May 2026
> **App:** ARS Nepal (Aaba Ramilo Suru)
