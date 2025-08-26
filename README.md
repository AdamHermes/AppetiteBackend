# Run Server

`uvicorn app.main:app --reload --port 8000`


---

## API Endpoints (Current)

### Auth

* **`GET /api/v1/auth/me`**
  Returns the authenticated user’s profile (uid, email, provider).

  > Requires `Authorization: Bearer <Firebase ID Token>`

---

### Recipes

* **`GET /api/v1/recipes/by-contributor/{uid}`**
  Returns all recipes contributed by the specified user.

  * Supports pagination with `?limit=N& page_token=<docId>`
  * Response:

    ```json
    {
      "items": [ { "id": "...", "name": "...", ... } ],
      "nextPageToken": "docId" | null
    }
    ```

* **`GET /api/v1/recipes/me`**
  Convenience endpoint — returns recipes of the currently authenticated user.

  > Requires `Authorization: Bearer <Firebase ID Token>`

---

### Debug

* **`GET /api/v1/debug/firebase`**
  Returns Firebase project and app initialization info.

---

⚠️ **Notes**

* All `/me` endpoints require a valid Firebase ID token in the `Authorization` header.
* Recipe queries return normalized Firestore documents with an added `id` field (document ID).


# Database Initialization

Still update ...