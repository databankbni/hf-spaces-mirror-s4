import bcrypt
from database import supabase_client
import sys

def get_password_hash(password: str):
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def main():
    if len(sys.argv) > 1:
        new_password = sys.argv[1]
    else:
        new_password = "Ruvain3565" # Default password from .env or a standard one
        
    print(f"Setting admin password to: {new_password}")
    
    if not supabase_client:
        print("Error: Supabase client not initialized.")
        return
        
    try:
        # Check if admin exists
        res = supabase_client.table('app_users').select('*').eq('username', 'admin').execute()
        if not res.data:
            print("Error: admin user not found in database.")
            return
            
        hashed = get_password_hash(new_password)
        # Update admin password hash
        supabase_client.table('app_users').update({
            'password_hash': hashed
        }).eq('username', 'admin').execute()
        
        print("Success: Admin password successfully updated in Supabase database!")
    except Exception as e:
        print(f"Error updating admin password: {e}")

if __name__ == "__main__":
    main()
