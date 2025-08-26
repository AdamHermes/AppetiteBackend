# Server Run

uvicorn app.main:app --reload --port 8000
http://127.0.0.1:8000/v1/debug/firebase


# Database Initialization

## Upload data to firebase cloud
python import_foodcom_to_firestore.py \
  --recipes_csv /path/to/RAW_recipes.csv \
  --interactions_csv /path/to/RAW_interactions.csv

## Upload testing small chunk first:
python import_foodcom_to_firestore.py \
  --recipes_csv RAW_recipes.csv --interactions_csv RAW_interactions.csv \
  --limit_recipes 1000 --limit_interactions 5000

python db_init/import_foodcom_to_firestore.py \
  --recipes_csv /Users/hainguyen/University/SecondYear/Sem3/Appetite-BACKEND/database_init/RAW_recipes.csv \
  --interactions_csv /Users/hainguyen/University/SecondYear/Sem3/Appetite-BACKEND/database_init/RAW_interactions.csv


export GOOGLE_APPLICATION_CREDENTIALS=/path/to/serviceAccount.json

## Extract top n of recipes from database
python db_init/slice_foodcom.py \
  --recipes db_init/RAW_recipes.csv \
  --interactions db_init/RAW_interactions.csv \
  --out_recipes db_init/recipes_100.csv \
  --out_interactions db_init/interactions_100.csv \
  --n 100