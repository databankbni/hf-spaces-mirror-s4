import os
import sys
import json
import hashlib
import base64
import requests
import random
import string
from urllib.parse import quote_plus
from cryptography.hazmat.primitives.asymmetric import padding, rsa
import contextvars

chat_id_var = contextvars.ContextVar('chat_id', default=None)

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

# RSA Public Key parameters from decompiled VisionIAS app
RSA_MODULUS = 24129022236312721742693180042339977158718711108040454737705552686654466471586346200909018003483544199357163091838963760195988569141776932564505751964345848896581118826287490130902472393207334535880705226091319890688151465096133924712182503664434757016435586645738719869154494171392053442780490920844081488457848282052387064552292512024828875992432875227823901176883611370892985665261638600642494542345968553491805826133638859118788265367076623410904745831328429241098282844425397692217644976641060802274591604793249170211240653935807908458987059447261794232423496305603282259103678386620574967456536694164399057699109
RSA_EXPONENT = 65537

# Load public key
public_key = rsa.RSAPublicNumbers(RSA_EXPONENT, RSA_MODULUS).public_key()

def android_base64_encode(data_bytes):
    b64 = base64.b64encode(data_bytes).decode('utf-8')
    # Wrap at 76 characters and append trailing newline
    lines = [b64[i:i+76] for i in range(0, len(b64), 76)]
    return "\n".join(lines) + "\n"

def rsa_encrypt(data_bytes):
    ciphertext = public_key.encrypt(
        data_bytes,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA1()),
            algorithm=hashes.SHA1(),
            label=None
        )
    )
    return android_base64_encode(ciphertext)

def pkcs7_pad(data):
    pad_len = 16 - (len(data) % 16)
    return data + bytes([pad_len] * pad_len)

def pkcs7_unpad(data):
    pad_len = data[-1]
    return data[:-pad_len]

def aes_encrypt(aes_key, iv, plaintext_bytes):
    padded_data = pkcs7_pad(plaintext_bytes)
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
    encryptor = cipher.encryptor()
    ciphertext = encryptor.update(padded_data) + encryptor.finalize()
    
    # Format: Base64(IV) + Base64(Ciphertext) using Android-style Base64
    iv_b64 = android_base64_encode(iv)
    ciphertext_b64 = android_base64_encode(ciphertext)
    return iv_b64 + ciphertext_b64

def aes_decrypt(aes_key, response_str):
    # Split: first 24 chars are Base64(IV) (16 bytes = 24 base64 chars with newline)
    iv_b64 = response_str[:24].strip()
    ciphertext_b64 = response_str[24:].strip()
    
    iv = base64.b64decode(iv_b64)
    ciphertext = base64.b64decode(ciphertext_b64)
    
    cipher = Cipher(algorithms.AES(aes_key), modes.CBC(iv))
    decryptor = cipher.decryptor()
    decrypted_padded = decryptor.update(ciphertext) + decryptor.finalize()
    return pkcs7_unpad(decrypted_padded).decode('utf-8')

def get_session_id(device_id, fcm_token="dummy_fcm_token_xyz", api_level="30", device_name="Pixel 5"):
    token_params = {
        "android_id": device_id,
        "op": "NEW_TOKEN",
        "token": fcm_token,
        "a_level": api_level,
        "device_name": device_name,
        "app_v": "134",
        "newTokenRequest": "true",
        "version": 134,
        "platform": "Android"
    }
    
    aes_key = os.urandom(16)
    iv = os.urandom(16)
    
    json_str = json.dumps(token_params, separators=(',', ':'))
    aes_encrypted = aes_encrypt(aes_key, iv, json_str.encode('utf-8'))
    aes_key_b64 = android_base64_encode(aes_key)
    session_encrypted = rsa_encrypt(aes_key_b64.encode('utf-8'))
    platform_encrypted = rsa_encrypt(b"Android")
    
    payload = {
        "data": quote_plus(aes_encrypted),
        "session": session_encrypted,
        "platform": platform_encrypted
    }
    
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; Pixel 5 Build/RQ3A.210805.001.A1)"
    }
    
    url = "https://api.ajayvision.com/api/v5/token"
    res = requests.post(url, json=payload, headers=headers)
    if res.status_code == 200:
        dec_response = aes_decrypt(aes_key, res.text.strip())
        token_data = json.loads(dec_response)
        return token_data.get("session_id")
    return None

def send_encrypted_request(url, params):
    # Automatically append version and platform to the inner payload
    if "version" not in params:
        params["version"] = "134"
    if "platform" not in params:
        params["platform"] = "Android"

    # Automatically fetch session_id if not present and this is not the token endpoint itself
    if "session_id" not in params and not url.endswith("/token"):
        session_id = None
        device_id = None
        
        # Only reuse saved session for non-auth / normal API endpoints
        is_auth_endpoint = any(url.endswith(suffix) for suffix in ["/login", "/forgot/pass/key", "/update"])
        if not is_auth_endpoint:
            # Try to locate session file. First check user-specific session if chat_id_var is set.
            session_file = None
            paths_to_check = []
            
            chat_id = chat_id_var.get()
            current_dir = os.path.dirname(os.path.abspath(__file__))
            if chat_id:
                paths_to_check.extend([
                    os.path.join(current_dir, "sessions", f"session_{chat_id}.json"),
                    os.path.join(current_dir, "vision_course", "sessions", f"session_{chat_id}.json")
                ])
                local_scratch = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity-ide", "scratch")
                if os.name == 'nt' and os.path.exists(local_scratch):
                    paths_to_check.extend([
                        os.path.join(local_scratch, "sessions", f"session_{chat_id}.json"),
                        os.path.join(local_scratch, "vision_course", "sessions", f"session_{chat_id}.json")
                    ])
                    
            # Add fallback global paths
            paths_to_check.extend([
                os.path.join(current_dir, "login_session.json"),
                os.path.join(current_dir, "vision_course", "login_session.json")
            ])
            local_scratch = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity-ide", "scratch")
            if os.name == 'nt' and os.path.exists(local_scratch):
                paths_to_check.extend([
                    os.path.join(local_scratch, "login_session.json"),
                    os.path.join(local_scratch, "vision_course", "login_session.json")
                ])
                
            for path in paths_to_check:
                if os.path.exists(path):
                    session_file = path
                    break
                    
            if session_file:
                try:
                    with open(session_file, "r", encoding="utf-8") as f:
                        sess_data = json.load(f)
                        session_id = sess_data.get("session_id")
                        device_id = sess_data.get("device_id")
                except Exception as e:
                    print(f"Error loading session: {e}")
                
        if session_id and device_id:
            params["session_id"] = session_id
            if "device_id" not in params:
                params["device_id"] = device_id
        else:
            device_id = params.get("device_id") or params.get("android_id") or ''.join(random.choices(string.hexdigits.lower(), k=16))
            session_id = get_session_id(device_id)
            if session_id:
                params["session_id"] = session_id

    # Convert to JSON string
    json_str = json.dumps(params, separators=(',', ':'))
    print(f"[*] Request JSON: {json_str}")
    
    # Generate random AES Key and IV
    aes_key = os.urandom(16)
    iv = os.urandom(16)
    
    # Encrypt data using AES
    aes_encrypted = aes_encrypt(aes_key, iv, json_str.encode('utf-8'))
    
    # Encrypt AES key using RSA (with trailing newline inside rsa_encrypt)
    aes_key_b64 = android_base64_encode(aes_key)
    session_encrypted = rsa_encrypt(aes_key_b64.encode('utf-8'))
    
    # Encrypt platform ("Android") using RSA (with trailing newline inside rsa_encrypt)
    platform_encrypted = rsa_encrypt(b"Android")
    
    # Create final request payload
    payload = {
        "data": quote_plus(aes_encrypted),
        "session": session_encrypted,
        "platform": platform_encrypted
    }
    
    headers = {
        "Content-Type": "application/json; charset=UTF-8",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; Pixel 5 Build/RQ3A.210805.001.A1)"
    }
    print(f"[*] POST {url}")
    print(f"[*] Request headers: {json.dumps(headers, indent=2)}")
    print(f"[*] Request payload keys: {list(payload.keys())}")
    print(f"[*] Request payload lengths: data={len(payload['data'])}, session={len(payload['session'])}, platform={len(payload['platform'])}")
    
    response = requests.post(url, json=payload, headers=headers)
    print(f"[+] Response status: {response.status_code}")
    print(f"[+] Response headers: {json.dumps(dict(response.headers), indent=2)}")
    
    enc_response_text = response.text.strip()
    
    if not enc_response_text:
        return None
        
    try:
        # Check if response is not encrypted (e.g. error json)
        res_json = json.loads(enc_response_text)
        return res_json
    except json.JSONDecodeError:
        pass
        
    try:
        dec_response = aes_decrypt(aes_key, enc_response_text)
        return json.loads(dec_response)
    except Exception as e:
        print(f"[!] Failed to decrypt response: {e}")
        print(f"[*] Raw response was: {repr(enc_response_text)}")
        return None

def login(email, password, chat_id=None):
    if chat_id:
        chat_id_var.set(chat_id)
    # Hash password in MD5
    md5_password = hashlib.md5(password.encode('utf-8')).hexdigest()
    
    # Generate random device values
    device_id = ''.join(random.choices(string.hexdigits.lower(), k=16))
    fcm_token = "dummy_fcm_token_" + ''.join(random.choices(string.ascii_letters, k=20))
    api_level = "30"
    device_name = "Pixel 5"
    
    # Prepare query params dict
    params = {
        "login": email,
        "passwd": md5_password,
        "version": "134",
        "device_id": device_id,
        "fcm_token": fcm_token,
        "api_level": api_level,
        "device_name": device_name,
        "plain_password": password
    }
    
    print("[*] Sending login request...")
    url = "https://api.ajayvision.com/api/v5/login"
    
    res = send_encrypted_request(url, params)
    if res:
        print("[+] Response:")
        print(json.dumps(res, indent=4))
        # Save session if no error
        data_part = res.get("data", {})
        if not data_part.get("error", True):
            # Save the session_id and device_id into the response JSON
            res["session_id"] = data_part.get("uid")
            res["device_id"] = params.get("device_id")
            res["fcm_token"] = params.get("fcm_token")
            
            # Save the raw JSON string to both locations
            current_dir = os.path.dirname(os.path.abspath(__file__))
            paths = [
                os.path.join(current_dir, "login_session.json"),
                os.path.join(current_dir, "vision_course", "login_session.json")
            ]
            local_scratch = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity-ide", "scratch")
            if os.name == 'nt' and os.path.exists(local_scratch):
                paths.append(os.path.join(local_scratch, "login_session.json"))
                paths.append(os.path.join(local_scratch, "vision_course", "login_session.json"))
                
            # Add user-specific paths
            resolved_chat_id = chat_id or chat_id_var.get()
            if resolved_chat_id:
                paths.extend([
                    os.path.join(current_dir, "sessions", f"session_{resolved_chat_id}.json"),
                    os.path.join(current_dir, "vision_course", "sessions", f"session_{resolved_chat_id}.json")
                ])
                if os.name == 'nt' and os.path.exists(local_scratch):
                    paths.extend([
                        os.path.join(local_scratch, "sessions", f"session_{resolved_chat_id}.json"),
                        os.path.join(local_scratch, "vision_course", "sessions", f"session_{resolved_chat_id}.json")
                    ])
                    
            for path in paths:
                try:
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(json.dumps(res, indent=4))
                    print(f"[+] Session saved to {path}")
                except Exception as e:
                    print(f"[-] Failed to save session to {path}: {e}")
        return res
    else:
        print("[!] Login failed or returned empty/error response.")
        return None

def request_otp(email, chat_id=None):
    if chat_id:
        chat_id_var.set(chat_id)
    params = {
        "email": email,
        "process": "request_otp"
    }
    print(f"[*] Sending OTP request for {email}...")
    url = "https://api.ajayvision.com/api/v5/forgot/pass/key"
    res = send_encrypted_request(url, params)
    if res:
        print("[+] Response:")
        print(json.dumps(res, indent=4))
        return res
    else:
        print("[!] OTP request failed.")
        return None

def verify_otp(email, otp, chat_id=None):
    if chat_id:
        chat_id_var.set(chat_id)
    params = {
        "email": email,
        "process": "compare_otp",
        "otp": otp
    }
    print(f"[*] Verifying OTP {otp} for {email}...")
    url = "https://api.ajayvision.com/api/v5/forgot/pass/key"
    res = send_encrypted_request(url, params)
    if res:
        print("[+] Response:")
        print(json.dumps(res, indent=4))
        return res
    else:
        print("[!] OTP verification failed.")
        return None

def update_password(email, new_password, otp, chat_id=None):
    if chat_id:
        chat_id_var.set(chat_id)
    md5_password = hashlib.md5(new_password.encode('utf-8')).hexdigest()
    device_id = ''.join(random.choices(string.hexdigits.lower(), k=16))
    fcm_token = "dummy_fcm_token_" + ''.join(random.choices(string.ascii_letters, k=20))
    
    params = {
        "email": email,
        "password": md5_password,
        "plain_password": new_password,
        "device_id": device_id,
        "version": "134",
        "fcm_token": fcm_token,
        "api_level": "30",
        "otp": otp,
        "device_name": "Pixel 5"
    }
    print(f"[*] Sending password update request for {email}...")
    url = "https://api.ajayvision.com/api/v5/update"
    res = send_encrypted_request(url, params)
    if res:
        print("[+] Password update response:")
        print(json.dumps(res, indent=4))
        return res
    else:
        print("[!] Password update failed.")
        return None

def interactive_mode():
    print("=" * 50)
    print("        VisionIAS Account Management Tool")
    print("=" * 50)
    print("1. Log in to an account")
    print("2. Reset password (forgot password flow)")
    print("3. Exit")
    choice = input("Enter choice (1-3): ").strip()
    
    if choice == '1':
        email = input("Enter email: ").strip()
        password = input("Enter password: ").strip()
        login(email, password)
    elif choice == '2':
        email = input("Enter registered email: ").strip()
        res = request_otp(email)
        if not res:
            return
        
        response_data = res.get("response", {})
        if response_data.get("msg") != "Success":
            print("[!] Request did not succeed. Please check your email and try again.")
            return
            
        print("[+] Please check your email for the 4-digit verification code.")
        otp = input("Enter 4-digit OTP: ").strip()
        
        res_verify = verify_otp(email, otp)
        if not res_verify:
            return
            
        if res_verify.get("response", {}).get("msg") != "Success":
            print("[!] OTP verification failed.")
            return
            
        print("[+] OTP verified successfully!")
        new_pwd = input("Enter new password: ").strip()
        res_update = update_password(email, new_pwd, otp)
        
        if res_update and res_update.get("response", {}).get("msg") == "Success":
            print("[+] Password reset successfully! Now logging in with your new password...")
            login(email, new_pwd)
        else:
            print("[!] Failed to update password.")
    else:
        print("Goodbye!")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        interactive_mode()
        sys.exit(0)
        
    action = sys.argv[1].lower()
    if action == "login":
        if len(sys.argv) < 4:
            print("Usage: python visionias_login.py login <email> <password>")
            sys.exit(1)
        login(sys.argv[2], sys.argv[3])
    elif action == "request-otp":
        if len(sys.argv) < 3:
            print("Usage: python visionias_login.py request-otp <email>")
            sys.exit(1)
        request_otp(sys.argv[2])
    elif action == "verify-otp":
        if len(sys.argv) < 4:
            print("Usage: python visionias_login.py verify-otp <email> <otp>")
            sys.exit(1)
        verify_otp(sys.argv[2], sys.argv[3])
    elif action == "reset-password":
        if len(sys.argv) < 5:
            print("Usage: python visionias_login.py reset-password <email> <otp> <new_password>")
            sys.exit(1)
        res_update = update_password(sys.argv[2], sys.argv[4], sys.argv[3])
        if res_update and res_update.get("response", {}).get("msg") == "Success":
            print("[+] Password updated successfully! Logging in...")
            login(sys.argv[2], sys.argv[4])
    elif action == "interactive":
        interactive_mode()
    else:
        print(f"Unknown action: {action}")
        print("Supported actions: login, request-otp, verify-otp, reset-password, interactive")
        sys.exit(1)
