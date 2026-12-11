# MediLink

## Seeding the database

The Doctor Search page and the Interactive Map read their data from the
database. To fill it with sample data, run this from the project root:

```
python seed.py
```

The script creates the `specialties`, `doctors` and `trauma_centers` tables if
they do not exist, clears any previously seeded rows, and inserts 24 sample
doctors across 7 specialties plus 12 sample trauma centers. It prints a
confirmation when it finishes, and running it again replaces the same sample
data instead of duplicating it.

## Finding nearby trauma centers

Open the Interactive Map and choose the **Trauma Centers** filter. The page asks
for your location, then lists the trauma centers nearest to you with the
distance in kilometres and marks each one on the map in red.

Selecting a center shows its address, phone number, trauma level and 24/7
emergency status; missing fields read "Not available". **Start Navigation**
opens Google Maps directions from your location to that center in a new tab.

If location access is denied, the map falls back to the Kathmandu city view and
says so. The same data is available as JSON from
`/api/trauma-centers?lat=<latitude>&lng=<longitude>`, sorted nearest first.
