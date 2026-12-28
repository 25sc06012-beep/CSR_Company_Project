from db_connection import connect_database

db = connect_database()

for collection_name in ["csr_projects", "csr_companies"]:
    collection = db[collection_name]
    print("\n" + "=" * 50)
    print("COLLECTION:", collection_name)
    print("TOTAL RECORDS:", collection.count_documents({}))

    sample = collection.find_one()
    if sample:
        print("AVAILABLE FIELDS:")
        for key, value in sample.items():
            print(key, ":", str(value)[:250])
    else:
        print("NO RECORDS FOUND")
