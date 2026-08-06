import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate(
    "stokistan-332f5-firebase-adminsdk-fbsvc-5b6cddb01e.json"
)

if not firebase_admin._apps:
    firebase_admin.initialize_app(cred)

db = firestore.client()