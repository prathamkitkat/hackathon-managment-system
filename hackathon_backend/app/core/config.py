import os
from dotenv import load_dotenv
from supabase import create_client, Client

# Load variables from .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

print("URL:", SUPABASE_URL)
print("KEY:", SUPABASE_KEY[:20] if SUPABASE_KEY else "NONE")
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("🚨 Missing Supabase credentials! Check your .env file.")

# Create the global database client
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)