import firebase_admin
from firebase_admin import credentials, firestore
import index_data
from models import ETF
from index_data import IndexEnum,INDEX_MAP
from init_firebase import db

# # Initialize Firebase Admin SDK
# cred = credentials.Certificate('stokistan-332f5-firebase-adminsdk-fbsvc-5b6cddb01e.json')
# firebase_admin.initialize_app(cred)
# db = firestore.client()


def getAllEtf():
    try:
        docs = db.collection('ETF').stream()
        etf_list = []
        for doc in docs:
            data = doc.to_dict()
            data['id'] = doc.id  # include document ID
            print(data)
            data['keyPeople'] = data.pop('Key People', [])
            data['etfName'] = data.pop('EtfName',"")
            data['description'] = data.pop('Description','')
            
            etf_list.append(ETF(**data))
            print(etf_list)
        return {"etfs": etf_list}
    except Exception as e:
        print(f'error{e}')

def rename_field():
    docs = db.collection("ETF").stream()

    for doc in docs:
        data = doc.to_dict()

        if " Key People" in data:  # old wrong field
            print(f"Fixing doc: {doc.id}")

            db.collection("ETF").document(doc.id).update({
                "Key People": data[" Key People"],   # create correct field
                " Key People": firestore.DELETE_FIELD  # delete wrong field
            })

    print("Done!")

def add_kse_30_data():
    for companies in index_data.kse_30:
        db.collection("kse_30").document(companies.symbol).set({
            "name": companies.name,
            "sector": companies.sector,
            "symbol": companies.symbol
    })




if __name__ == "__main__":
    getAllEtf()