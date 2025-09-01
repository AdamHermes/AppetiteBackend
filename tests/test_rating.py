import requests

BASE_URL = "http://127.0.0.1:8000"
RECIPE_ID = "00bsstSBoHQEgdU01Vfu"
ID_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6ImVmMjQ4ZjQyZjc0YWUwZjk0OTIwYWY5YTlhMDEzMTdlZjJkMzVmZTEiLCJ0eXAiOiJKV1QifQ.eyJuYW1lIjoianVqdXN0dSIsImlzcyI6Imh0dHBzOi8vc2VjdXJldG9rZW4uZ29vZ2xlLmNvbS9hbmRyb2lkcHJvamVjdC1kY2QzZSIsImF1ZCI6ImFuZHJvaWRwcm9qZWN0LWRjZDNlIiwiYXV0aF90aW1lIjoxNzU2NjU2NjEzLCJ1c2VyX2lkIjoiRE9XeDd0WWoxbVdwUG5IUDNnSUlUTUQ3Q25sMiIsInN1YiI6IkRPV3g3dFlqMW1XcFBuSFAzZ0lJVE1EN0NubDIiLCJpYXQiOjE3NTY2NTY2MTQsImV4cCI6MTc1NjY2MDIxNCwiZW1haWwiOiJsZWtpbWNoYXVAZ21haWwuY29tIiwiZW1haWxfdmVyaWZpZWQiOmZhbHNlLCJmaXJlYmFzZSI6eyJpZGVudGl0aWVzIjp7ImVtYWlsIjpbImxla2ltY2hhdUBnbWFpbC5jb20iXX0sInNpZ25faW5fcHJvdmlkZXIiOiJwYXNzd29yZCJ9fQ.cJBo2nwFTize8bnFVAj_PMLPEBbH_EPCL14lkbAcH5C90SH-LyjKvzO3ZF_DYGDR34rbQREfUk2DHB9l3CI-bjcpUB510CEedaF9LVRKBG5_DgNP50MYaR0XKGysSwNjlhvxjkLy78VCzFXgzrv9uMUnSQ16l5sEPrMoWu7vpRuatseoFUcJ4JwGXVYAGbdqG2bJ8G5hKcxGwjlui9AA8WNJ5XtHj3vwtG59OK7BpWbjwz9AmzDMPhbj6Ol6vtPOplh5AqGHdkQL6SE3cugwaE4Cho1nlzGNgSqpRqepVlgsWcdeXyYno05MFD4mc3bMRm9ba_FRFuyJ69I3AmFU6w"
headers = {
    "Authorization": f"Bearer {ID_TOKEN}",
    "Content-Type": "application/json"
}

def test_rate_recipe(value: int):
    url = f"{BASE_URL}/api/v1/recipes/{RECIPE_ID}/rate"
    data = {"value": value}
    response = requests.post(url, headers=headers, json=data)
    print("Status:", response.status_code)
    print("Response:", response.json())

if __name__ == "__main__":
    # Test with a rating value (1-5)
    test_rate_recipe(4)