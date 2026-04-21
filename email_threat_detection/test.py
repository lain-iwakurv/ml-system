from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/admin.directory.user.readonly"
]

credentials = service_account.Credentials.from_service_account_file(
    "service-account.json",
    scopes=SCOPES
)

delegated = credentials.with_subject("pleaseaplus@pleasealus.kz")  # твой админ

service = build("admin", "directory_v1", credentials=delegated)

results = service.users().list(customer="my_customer").execute()

users = results.get("users", [])

for u in users:
    print(u["primaryEmail"])