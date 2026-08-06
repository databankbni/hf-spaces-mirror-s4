from database import supabase_client
import json

if not supabase_client:
    print("Supabase client is not initialized.")
else:
    try:
        res = supabase_client.table('app_users').select('*').limit(1).execute()
        print("app_users sample:", json.dumps(res.data, indent=2))
    except Exception as e:
        print("Error querying app_users:", e)
