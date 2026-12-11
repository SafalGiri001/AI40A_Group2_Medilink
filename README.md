# MediLink

## Seeding the database

The Doctor Search page reads its doctors and specialties from the database. To
fill it with sample data, run this from the project root:

```
python seed.py
```

The script creates the `specialties` and `doctors` tables if they do not exist,
clears any previously seeded rows, and inserts 24 sample doctors across 7
specialties. It prints a confirmation when it finishes, and running it again
replaces the same sample data instead of duplicating it.
