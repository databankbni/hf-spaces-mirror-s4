const WebSocket = require('ws');
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

// HTTP sunucusu oluşturun (Hugging Face standart portu 7860 kullanır)
const server = http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/plain' });
    res.end('Friends sys WebSocket Server is running.');
});

const wss = new WebSocket.Server({ server });

const PORT = process.env.PORT || 7860;

const USERS_FILE = path.join(__dirname, 'users.json');
const DATA_FILE = path.join(__dirname, 'data.json');
const USERS_BACKUP = USERS_FILE + '.bak';
const DATA_BACKUP = DATA_FILE + '.bak';

// Security constants
const MAX_USERNAME_LENGTH = 24;
const MIN_USERNAME_LENGTH = 3;
const MAX_PASSWORD_LENGTH = 64;
const MIN_PASSWORD_LENGTH = 6;
const MAX_EMAIL_LENGTH = 64;
const MAX_MESSAGE_LENGTH = 1024;
const MAX_SKIN_LENGTH = 256;
const MAX_CONNECTIONS_PER_IP = 3;
const MAX_LOGIN_ATTEMPTS = 5;
const LOGIN_BAN_DURATION_MS = 30000; // 30 second temp ban after too many failures
const RATE_LIMIT_WINDOW_MS = 1000; // 1 second window
const MAX_ACTIONS_PER_WINDOW = 10; // max actions per second

// Username regex: only alphanumeric and underscores
const USERNAME_REGEX = /^[a-zA-Z0-9_]+$/;

let users = {};
let serverData = {};

// --- Security state ---
const ipConnections = new Map(); // ip -> count
const ipLoginAttempts = new Map(); // ip -> { count, banUntil }
const ipRateLimits = new Map();   // ip -> { count, windowStart }

function isRateLimited(ip) {
    const now = Date.now();
    let rl = ipRateLimits.get(ip);
    if (!rl || now - rl.windowStart > RATE_LIMIT_WINDOW_MS) {
        rl = { count: 0, windowStart: now };
        ipRateLimits.set(ip, rl);
    }
    rl.count++;
    return rl.count > MAX_ACTIONS_PER_WINDOW;
}

function checkLoginBan(ip) {
    const entry = ipLoginAttempts.get(ip);
    if (!entry) return false;
    if (entry.count >= MAX_LOGIN_ATTEMPTS && Date.now() - entry.banUntil < 0) {
        return true;
    }
    if (Date.now() - entry.banUntil >= 0 && entry.count >= MAX_LOGIN_ATTEMPTS) {
        // Reset after ban expires
        ipLoginAttempts.delete(ip);
        return false;
    }
    return false;
}

function recordLoginAttempt(ip, success) {
    let entry = ipLoginAttempts.get(ip);
    if (!entry) {
        entry = { count: 0, banUntil: 0 };
        ipLoginAttempts.set(ip, entry);
    }
    if (success) {
        ipLoginAttempts.delete(ip);
        return;
    }
    entry.count++;
    if (entry.count >= MAX_LOGIN_ATTEMPTS) {
        entry.banUntil = Date.now() + LOGIN_BAN_DURATION_MS;
        console.log(`[SECURITY] IP ${ip} banned for ${LOGIN_BAN_DURATION_MS}ms (too many login failures)`);
    }
}

function isValidUsername(name) {
    return typeof name === 'string' && name.length >= MIN_USERNAME_LENGTH && name.length <= MAX_USERNAME_LENGTH && USERNAME_REGEX.test(name);
}

function isValidEmail(email) {
    return typeof email === 'string' && email.length <= MAX_EMAIL_LENGTH;
}

function isValidPassword(pw) {
    return typeof pw === 'string' && pw.length >= MIN_PASSWORD_LENGTH && pw.length <= MAX_PASSWORD_LENGTH;
}

// --- Data loading with integrity ---

function loadJSONSafe(filePath) {
    try {
        if (fs.existsSync(filePath)) {
            const raw = fs.readFileSync(filePath, 'utf8');
            // Basic JSON integrity check
            JSON.parse(raw);
            return raw;
        }
    } catch (e) {
        console.error(`[SECURITY] Corrupted data file: ${filePath}, attempting backup...`);
        // Try loading from backup
        const bakPath = filePath + '.bak';
        if (fs.existsSync(bakPath)) {
            try {
                const bakRaw = fs.readFileSync(bakPath, 'utf8');
                JSON.parse(bakRaw); // verify
                console.log(`[SECURITY] Recovered ${filePath} from backup`);
                fs.writeFileSync(filePath, bakRaw, 'utf8');
                return bakRaw;
            } catch (e2) {
                console.error(`[SECURITY] Backup also corrupted for ${filePath}`);
            }
        }
    }
    return null;
}

function loadData() {
    // Load users
    const rawUsers = loadJSONSafe(USERS_FILE);
    if (rawUsers) {
        try {
            const parsed = JSON.parse(rawUsers);
            for (const [uname, data] of Object.entries(parsed)) {
                if (typeof data === 'string') {
                    // Old format: just a password string
                    const hashed = hashPassword(data);
                    users[uname] = { password: hashed, email: "" };
                    console.log(`[SECURITY] Migrated plain-text password for '${uname}' to hash`);
                } else if (data && typeof data === 'object' && data.password) {
                    // Ensure password is hashed
                    if (data.password.length !== 64 || !/^[a-f0-9]+$/.test(data.password)) {
                        // Plain text password detected — hash it
                        data.password = hashPassword(data.password);
                        console.log(`[SECURITY] Migrated plain-text password for '${uname}' to hash`);
                    }
                    users[uname] = data;
                }
            }
        } catch (e) {
            console.error('[SECURITY] Failed to parse users file');
        }
    }

    // Load server data
    const rawData = loadJSONSafe(DATA_FILE);
    if (rawData) {
        try {
            serverData = JSON.parse(rawData);
        } catch (e) {
            console.error('[SECURITY] Failed to parse data file, starting fresh');
        }
    }

    // Save migrated data back
    saveData();
}

function saveData() {
    // Backup before overwrite
    try {
        if (fs.existsSync(USERS_FILE)) {
            const current = fs.readFileSync(USERS_FILE, 'utf8');
            fs.writeFileSync(USERS_BACKUP, current, 'utf8');
        }
        if (fs.existsSync(DATA_FILE)) {
            const current = fs.readFileSync(DATA_FILE, 'utf8');
            fs.writeFileSync(DATA_BACKUP, current, 'utf8');
        }
    } catch (e) {
        console.error('[SECURITY] Failed to create backups:', e.message);
    }

    // Atomic writes: write to temp then rename
    try {
        const usersTmp = USERS_FILE + '.tmp';
        const dataTmp = DATA_FILE + '.tmp';
        fs.writeFileSync(usersTmp, JSON.stringify(users, null, 2), 'utf8');
        fs.writeFileSync(dataTmp, JSON.stringify(serverData, null, 2), 'utf8');
        fs.renameSync(usersTmp, USERS_FILE);
        fs.renameSync(dataTmp, DATA_FILE);
    } catch (e) {
        console.error('[SECURITY] Failed to save data:', e.message);
    }
}

function sanitizeString(str, maxLen) {
    if (typeof str !== 'string') return '';
    // Remove null bytes and control characters (except newlines/tabs)
    let cleaned = str.replace(/[\0-\x08\x0B\x0C\x0E-\x1F\x7F]/g, '');
    if (cleaned.length > maxLen) cleaned = cleaned.substring(0, maxLen);
    return cleaned;
}

function getUserData(username) {
    if (!serverData[username]) {
        serverData[username] = { friends: [], requests: [], offlineMessages: [] };
    }
    return serverData[username];
}

loadData();

// --- Version Info ---
let serverVersionInfo = { version: "u0", downloadUrl: "" };
try {
    const vRaw = fs.readFileSync(path.join(__dirname, 'version.json'), 'utf8');
    serverVersionInfo = JSON.parse(vRaw);
    console.log('[Version] Loaded version info:', serverVersionInfo.version);
} catch (e) {
    console.error('[Version] Failed to load version.json:', e.message);
}

// In-memory runtime data
const connectedUsers = new Map(); // username -> ws

console.log('[SECURITY] Rate limiting, brute-force protection, input validation enabled');

function hashPassword(password) {
    return crypto.createHash('sha256').update(password).digest('hex');
}

function generateToken() {
    return crypto.randomBytes(32).toString('hex'); // 64-char tokens (was 32)
}

// --- Auth helpers ---

/**
 * Validates that the connection is authenticated as the given username
 * by checking the token in the message against the stored token.
 */
function requireAuth(data, username) {
    if (!username) return false;
    if (!data.token) return false;
    const user = users[username];
    if (!user) return false;
    return user.token === data.token;
}

wss.on('connection', (ws, req) => {
    let currentUsername = null;
    const clientIp = (req && req.connection && req.connection.remoteAddress) || 'unknown';

    // --- Per-IP connection limiting ---
    let ipCount = ipConnections.get(clientIp) || 0;
    if (ipCount >= MAX_CONNECTIONS_PER_IP) {
        console.log(`[SECURITY] Rejected connection from ${clientIp}: too many connections`);
        ws.close(4001, 'Too many connections from this IP');
        return;
    }
    ipConnections.set(clientIp, ipCount + 1);

    ws.on('message', (message) => {
        // Rate limiting per IP
        if (isRateLimited(clientIp)) {
            console.log(`[SECURITY] Rate limited IP ${clientIp}`);
            return;
        }

        const str = typeof message === 'string' ? message : message.toString();
        if (!str.startsWith('{')) {
            return; // Ignore non-JSON
        }

        // Enforce maximum message size (256KB)
        if (str.length > 262144) {
            console.log(`[SECURITY] Oversized message (${str.length} bytes) from ${clientIp}`);
            return;
        }

        try {
            const data = JSON.parse(str);

            switch (data.type) {
                case 'version_check':
                    ws.send(JSON.stringify({
                        type: 'version_info',
                        version: serverVersionInfo.version,
                        downloadUrl: serverVersionInfo.downloadUrl
                    }));
                    break;
                case 'register':
                    if (data.username && data.password && data.email !== undefined) {
                        const uname = sanitizeString(String(data.username), MAX_USERNAME_LENGTH).toLowerCase();

                        // Validate inputs
                        if (!isValidUsername(uname)) {
                            ws.send(JSON.stringify({ type: 'register_failed', message: 'socials.error.invalidUsername' }));
                            return;
                        }
                        if (!isValidPassword(data.password)) {
                            ws.send(JSON.stringify({ type: 'register_failed', message: 'socials.error.invalidPassword' }));
                            return;
                        }
                        if (!isValidEmail(data.email)) {
                            ws.send(JSON.stringify({ type: 'register_failed', message: 'socials.error.invalidEmail' }));
                            return;
                        }

                        if (users[uname]) {
                            // Don't reveal if user exists — use same message for all failures
                            ws.send(JSON.stringify({ type: 'register_failed', message: 'socials.error.registrationFailed' }));
                            return;
                        }

                        const hashedPw = hashPassword(data.password);
                        users[uname] = { password: hashedPw, email: data.email };
                        const token = generateToken();
                        users[uname].token = token;
                        getUserData(uname);
                        saveData();

                        if (connectedUsers.has(uname)) {
                            const oldWs = connectedUsers.get(uname);
                            oldWs.close();
                        }
                        currentUsername = uname;
                        connectedUsers.set(currentUsername, ws);
                        console.log(`[AUTH] User registered & logged in: ${currentUsername} (IP: ${clientIp})`);

                        ws.send(JSON.stringify({ type: 'register_success', token: token }));
                        ws.send(JSON.stringify({ type: 'login_success', username: currentUsername, token: token }));

                        const uData = getUserData(currentUsername);
                        const friendsList = uData.friends.map(f => ({
                            username: f,
                            online: connectedUsers.has(f),
                            status: connectedUsers.has(f) ? "Online" : "Offline",
                            skin: users[f] ? (users[f].skin || "") : "",
                            openWorld: users[f] && users[f].openWorld ? {
                                worldName: users[f].openWorld.worldName,
                                code: users[f].openWorld.code
                            } : null
                        }));

                        const reqList = uData.requests.map(r => ({
                            username: r,
                            skin: users[r] ? (users[r].skin || "") : ""
                        }));

                        ws.send(JSON.stringify({
                            type: 'initial_data',
                            friends: friendsList,
                            requests: reqList
                        }));

                        broadcastStatusToFriends(currentUsername, true, "Online");
                    }
                    break;

                case 'login':
                    if (data.username && data.password) {
                        const uname = sanitizeString(String(data.username), MAX_USERNAME_LENGTH).toLowerCase();

                        // Check if IP is temp banned
                        if (checkLoginBan(clientIp)) {
                            ws.send(JSON.stringify({ type: 'login_failed', message: 'socials.error.tooManyAttempts' }));
                            return;
                        }

                        if (!isValidUsername(uname)) {
                            recordLoginAttempt(clientIp, false);
                            ws.send(JSON.stringify({ type: 'login_failed', message: 'socials.error.invalidCredentials' }));
                            return;
                        }

                        const user = users[uname];
                        if (!user) {
                            recordLoginAttempt(clientIp, false);
                            ws.send(JSON.stringify({ type: 'login_failed', message: 'socials.error.invalidCredentials' }));
                            return;
                        }

                        let pwValid = false;

                        // Handle Token Login
                        if (data.isToken) {
                            pwValid = (user.token && user.token === data.password);
                        } else {
                            // Handle Password Login
                            const hashedPassword = hashPassword(data.password);
                            pwValid = (user.password === hashedPassword);
                        }

                        if (!pwValid) {
                            recordLoginAttempt(clientIp, false);
                            ws.send(JSON.stringify({ type: 'login_failed', message: 'socials.error.invalidCredentials' }));
                            return;
                        }

                        // Successful login
                        recordLoginAttempt(clientIp, true);

                        // Generate a new token for the session (rotate tokens)
                        const token = generateToken();
                        user.token = token;
                        saveData();

                        if (connectedUsers.has(uname)) {
                            const oldWs = connectedUsers.get(uname);
                            oldWs.close();
                        }

                        currentUsername = uname;
                        connectedUsers.set(currentUsername, ws);
                        console.log(`[AUTH] User logged in: ${currentUsername} (IP: ${clientIp})`);

                        ws.send(JSON.stringify({ type: 'login_success', username: currentUsername, token: token }));

                        const uData = getUserData(currentUsername);

                        const friendsList = uData.friends.map(f => ({
                            username: f,
                            online: connectedUsers.has(f),
                            status: connectedUsers.has(f) ? "Online" : "Offline",
                            skin: users[f] ? (users[f].skin || "") : "",
                            openWorld: users[f] && users[f].openWorld ? {
                                worldName: users[f].openWorld.worldName,
                                code: users[f].openWorld.code
                            } : null
                        }));

                        const reqList = uData.requests.map(r => ({
                            username: r,
                            skin: users[r] ? (users[r].skin || "") : ""
                        }));

                        const pendingList = [];
                        for (const uname of Object.keys(users)) {
                            const targetData = getUserData(uname);
                            if (targetData.requests.includes(currentUsername)) {
                                pendingList.push({
                                    username: uname,
                                    skin: users[uname] ? (users[uname].skin || "") : ""
                                });
                            }
                        }

                        ws.send(JSON.stringify({
                            type: 'initial_data',
                            friends: friendsList,
                            requests: reqList,
                            pending: pendingList
                        }));

                        if (uData.offlineMessages.length > 0) {
                            uData.offlineMessages.forEach(msg => {
                                ws.send(JSON.stringify(msg));
                            });
                            uData.offlineMessages = [];
                            saveData();
                        }

                        broadcastStatusToFriends(currentUsername, true, "Online");
                    }
                    break;

                case 'add_friend':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        if (target === currentUsername) break;
                        if (!isValidUsername(target) || !users[target]) break;

                        const uData = getUserData(currentUsername);
                        const tData = getUserData(target);

                        if (uData.friends.includes(target)) break;
                        if (!tData.requests.includes(currentUsername)) {
                            tData.requests.push(currentUsername);
                            saveData();

                            ws.send(JSON.stringify({
                                type: 'friend_request_sent',
                                target: target,
                                skin: users[target] ? (users[target].skin || "") : ""
                            }));
                        }

                        const targetWs = connectedUsers.get(target);
                        if (targetWs) {
                            targetWs.send(JSON.stringify({
                                type: 'friend_request',
                                from: currentUsername,
                                skin: users[currentUsername] ? (users[currentUsername].skin || "") : ""
                            }));
                        }
                    }
                    break;

                case 'accept_friend':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const uData = getUserData(currentUsername);
                        const tData = getUserData(target);

                        const reqIndex = uData.requests.indexOf(target);
                        if (reqIndex > -1) {
                            uData.requests.splice(reqIndex, 1);

                            if (!uData.friends.includes(target)) uData.friends.push(target);
                            if (!tData.friends.includes(currentUsername)) tData.friends.push(currentUsername);

                            saveData();

                            const targetOnline = connectedUsers.has(target);
                            ws.send(JSON.stringify({
                                type: 'friend_added',
                                username: target,
                                online: targetOnline,
                                status: targetOnline ? "Online" : "Offline",
                                skin: users[target] ? (users[target].skin || "") : "",
                                openWorld: users[target] && users[target].openWorld ? {
                                    worldName: users[target].openWorld.worldName,
                                    code: users[target].openWorld.code
                                } : null
                            }));

                            const targetWs = connectedUsers.get(target);
                            if (targetWs) {
                                targetWs.send(JSON.stringify({
                                    type: 'friend_added',
                                    username: currentUsername,
                                    online: true,
                                    status: "Online",
                                    skin: users[currentUsername] ? (users[currentUsername].skin || "") : ""
                                }));
                            }
                        }
                    }
                    break;

                case 'refuse_friend':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const uData = getUserData(currentUsername);

                        const reqIndex = uData.requests.indexOf(target);
                        if (reqIndex > -1) {
                            uData.requests.splice(reqIndex, 1);
                            saveData();

                            ws.send(JSON.stringify({
                                type: 'friend_refused',
                                username: target
                            }));
                        }
                    }
                    break;

                case 'cancel_friend_request':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const tData = getUserData(target);

                        const reqIndex = tData.requests.indexOf(currentUsername);
                        if (reqIndex > -1) {
                            tData.requests.splice(reqIndex, 1);
                            saveData();

                            ws.send(JSON.stringify({
                                type: 'friend_request_cancelled',
                                target: target
                            }));
                        }
                    }
                    break;

                case 'remove_friend':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const uData = getUserData(currentUsername);
                        const tData = getUserData(target);

                        const idx1 = uData.friends.indexOf(target);
                        if (idx1 > -1) uData.friends.splice(idx1, 1);

                        const idx2 = tData.friends.indexOf(currentUsername);
                        if (idx2 > -1) tData.friends.splice(idx2, 1);

                        saveData();

                        ws.send(JSON.stringify({
                            type: 'friend_removed',
                            username: target
                        }));

                        const targetWs = connectedUsers.get(target);
                        if (targetWs) {
                            targetWs.send(JSON.stringify({
                                type: 'friend_removed',
                                username: currentUsername
                            }));
                        }
                    }
                    break;

                case 'send_message':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target && data.text) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const text = sanitizeString(String(data.text), MAX_MESSAGE_LENGTH);

                        if (!text) break; // Empty after sanitization

                        const msgObj = {
                            type: 'receive_message',
                            sender: currentUsername,
                            text: text,
                            timestamp: Date.now()
                        };

                        const targetWs = connectedUsers.get(target);
                        if (targetWs) {
                            targetWs.send(JSON.stringify(msgObj));
                        } else {
                            const tData = getUserData(target);
                            tData.offlineMessages.push(msgObj);
                            saveData();
                        }
                    }
                    break;

                case 'remove_message':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target && data.ts) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const msgObj = {
                            type: 'remove_message',
                            target: currentUsername,
                            ts: data.ts
                        };

                        const targetWs = connectedUsers.get(target);
                        if (targetWs) {
                            targetWs.send(JSON.stringify(msgObj));
                        } else {
                            const tData = getUserData(target);
                            tData.offlineMessages.push(msgObj);
                            saveData();
                        }
                    }
                    break;

                case 'search_users':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.query !== undefined) {
                        const query = sanitizeString(String(data.query), 64).toLowerCase().trim();
                        let results = [];

                        const uData = getUserData(currentUsername);

                        for (const uname of Object.keys(users)) {
                            if (uname === currentUsername) continue;
                            if (uData.friends.includes(uname)) continue;
                            if (uData.requests.includes(uname)) continue;

                            const tData = getUserData(uname);
                            if (tData.requests.includes(currentUsername)) continue;

                            if (query === '' || uname.toLowerCase().includes(query)) {
                                results.push({
                                    username: uname,
                                    skin: users[uname] ? (users[uname].skin || "") : ""
                                });
                            }
                            if (results.length >= 50) break;
                        }

                        ws.send(JSON.stringify({
                            type: 'search_results',
                            users: results
                        }));
                    }
                    break;

                case 'open_world':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.code && data.worldName) {
                        const code = sanitizeString(String(data.code), 64);
                        const worldName = sanitizeString(String(data.worldName), 256);
                        users[currentUsername].openWorld = { code: code, worldName: worldName };
                        saveData();
                        console.log(`[World] ${currentUsername} opened world: ${worldName} (code: ${code})`);
                        // Broadcast open world status to friends
                        const uData = getUserData(currentUsername);
                        uData.friends.forEach(friend => {
                            const friendWs = connectedUsers.get(friend);
                            if (friendWs) {
                                try {
                                    friendWs.send(JSON.stringify({
                                        type: 'friend_open_world',
                                        username: currentUsername,
                                        worldName: worldName,
                                        code: code
                                    }));
                                } catch (e) {}
                            }
                        });
                        ws.send(JSON.stringify({ type: 'open_world_success', code: code, worldName: worldName }));
                    }
                    break;

                case 'close_world':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (users[currentUsername] && users[currentUsername].openWorld) {
                        const oldWorld = users[currentUsername].openWorld;
                        delete users[currentUsername].openWorld;
                        saveData();
                        console.log(`[World] ${currentUsername} closed world: ${oldWorld.worldName}`);
                        // Broadcast close to friends
                        const uData = getUserData(currentUsername);
                        uData.friends.forEach(friend => {
                            const friendWs = connectedUsers.get(friend);
                            if (friendWs) {
                                try {
                                    friendWs.send(JSON.stringify({
                                        type: 'friend_close_world',
                                        username: currentUsername
                                    }));
                                } catch (e) {}
                            }
                        });
                        ws.send(JSON.stringify({ type: 'close_world_success' }));
                    }
                    break;

                case 'request_join':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const targetWs = connectedUsers.get(target);
                        const targetUser = users[target];
                        if (targetWs && targetUser && targetUser.openWorld) {
                            targetWs.send(JSON.stringify({
                                type: 'join_request',
                                from: currentUsername,
                                worldName: targetUser.openWorld.worldName,
                                code: targetUser.openWorld.code
                            }));
                            ws.send(JSON.stringify({
                                type: 'join_request_sent',
                                target: target,
                                worldName: targetUser.openWorld.worldName
                            }));
                        } else {
                            ws.send(JSON.stringify({ type: 'error', message: 'Player is not hosting an online world' }));
                        }
                    }
                    break;

                case 'invite_player':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const targetWs = connectedUsers.get(target);
                        const hostUser = users[currentUsername];
                        if (targetWs && hostUser && hostUser.openWorld) {
                            targetWs.send(JSON.stringify({
                                type: 'invite_received',
                                from: currentUsername,
                                worldName: hostUser.openWorld.worldName,
                                code: hostUser.openWorld.code
                            }));
                            ws.send(JSON.stringify({
                                type: 'invite_sent',
                                target: target,
                                worldName: hostUser.openWorld.worldName
                            }));
                        } else if (!hostUser || !hostUser.openWorld) {
                            ws.send(JSON.stringify({ type: 'error', message: 'You need to have an open world to invite players' }));
                        } else {
                            ws.send(JSON.stringify({ type: 'error', message: 'Player is not online' }));
                        }
                    }
                    break;

                case 'accept_join':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const targetWs = connectedUsers.get(target);
                        const hostUser = users[currentUsername];
                        if (targetWs && hostUser && hostUser.openWorld) {
                            targetWs.send(JSON.stringify({
                                type: 'join_accepted',
                                host: currentUsername,
                                code: hostUser.openWorld.code,
                                worldName: hostUser.openWorld.worldName
                            }));
                            ws.send(JSON.stringify({ type: 'success', message: 'Join request accepted' }));
                        } else {
                            ws.send(JSON.stringify({ type: 'error', message: 'You no longer have an open world' }));
                        }
                    }
                    break;

                case 'reject_join':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.target) {
                        const target = sanitizeString(String(data.target), MAX_USERNAME_LENGTH).toLowerCase();
                        const targetWs = connectedUsers.get(target);
                        if (targetWs) {
                            targetWs.send(JSON.stringify({
                                type: 'join_rejected',
                                host: currentUsername
                            }));
                        }
                        ws.send(JSON.stringify({ type: 'success', message: 'Join request rejected' }));
                    }
                    break;

                case 'set_skin':
                    if (!requireAuth(data, currentUsername)) { ws.send(JSON.stringify({ type: 'error', message: 'Not authenticated' })); return; }
                    if (data.skin !== undefined) {
                        const skin = sanitizeString(String(data.skin), MAX_SKIN_LENGTH);
                        users[currentUsername].skin = skin;
                        saveData();
                        broadcastStatusToFriends(currentUsername, true, "Online");
                    }
                    break;
            }
        } catch (e) {
            console.error("Error processing message:", e);
        }
    });

    ws.on('close', () => {
        // Decrement IP connection count
        const count = ipConnections.get(clientIp) || 0;
        if (count > 1) ipConnections.set(clientIp, count - 1);
        else ipConnections.delete(clientIp);

        if (currentUsername) {
            if (connectedUsers.get(currentUsername) === ws) {
                connectedUsers.delete(currentUsername);
                console.log(`User logged out: ${currentUsername}`);
                // Auto-close open world on disconnect
                if (users[currentUsername] && users[currentUsername].openWorld) {
                    delete users[currentUsername].openWorld;
                    saveData();
                }
                broadcastStatusToFriends(currentUsername, false, "Offline");
            }
        }
    });

    ws.on('error', (err) => {
        // Prevent crash on connection errors
        console.error(`[SECURITY] WebSocket error from ${clientIp}:`, err.message);
    });

    function broadcastStatusToFriends(username, online, status) {
        const uData = getUserData(username);
        if (!uData) return;

        uData.friends.forEach(friend => {
            const friendWs = connectedUsers.get(friend);
            if (friendWs) {
                try {
                    friendWs.send(JSON.stringify({
                        type: 'friend_status',
                        username: username,
                        online: online,
                        status: status,
                        skin: users[username] ? (users[username].skin || "") : "",
                        openWorld: users[username] && users[username].openWorld ? {
                            worldName: users[username].openWorld.worldName,
                            code: users[username].openWorld.code
                        } : null
                    }));
                } catch (e) {
                    // Ignore send errors
                }
            }
        });
    }
});

// Doğru yer: Sunucuyu dinlemeye başlatan kod bloğu dosyanın en dışında olmalıdır.
server.listen(PORT, () => {
    console.log(`Friends sys WebSocket Server started on port ${PORT}`);
    console.log('[SECURITY] Rate limiting, brute-force protection, input validation enabled');
});