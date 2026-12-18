# Mini-USOS

Backend do projektu z Baz Danych. PostgreSQL + Python (FastAPI, SQLAlchemy).

Stanislav Zalevskyi (288408), Bohdan Stasyshen (287714), Serhii Nadtochii (284146)

## Jak uruchomić

Trzeba mieć Pythona i Dockera.

Baza (pierwszy raz, potem wystarczy `docker start usos-pg`):

```bash
docker run --name usos-pg -e POSTGRES_PASSWORD=usos -e POSTGRES_DB=mini_usos -p 5432:5432 -d postgres:16
```

Backend:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

Seed tworzy tabele, indeksy, triggery i wrzuca dane testowe.

Swagger: http://localhost:8000/docs (Authorize, w username wpisujemy email)

## Konta testowe

Hasło do wszystkich: `haslo123`

- admin@pwr.pl
- jan.kowalski@pwr.pl (nauczyciel, BD)
- ewa.zielinska@pwr.pl (nauczyciel, PO)
- anna.nowak@student.pwr.pl (BD i PO)
- piotr.wisniewski@student.pwr.pl (BD)
- katarzyna.wojcik@student.pwr.pl (PO)

## Baza

10 tabel (`db/mini_usos.dbml`). Tabele tworzy SQLAlchemy (`app/models.py`), reszta jest w folderze `db/`:

- `01_indexes.sql` indeksy
- `02_audit_triggers.sql` trigger który zapisuje każdą zmianę do audit_log
- `03_rule_triggers.sql` triggery z regułami (rola nauczyciela/studenta, nauczyciel ocenia tylko swój przedmiot)
- `04_demo.sql` demo w psql, odpalane ręcznie:

```bash
docker exec -i usos-pg psql -U postgres -d mini_usos < db/04_demo.sql
```

Zapytania Z1, Z2, Z3 są w `app/queries.py`.

## Struktura

```
app/
  main.py        start, logowanie, błędy bazy
  database.py    połączenie z bazą
  db_setup.py    tworzy tabele i odpala pliki z db/
  models.py      tabele
  schemas.py     walidacja
  queries.py     Z1, Z2, Z3
  auth.py        hasła, JWT, role
  audit.py       created_by/updated_by, id usera dla triggera
  seed.py        dane testowe
  routers/       endpointy studenta, nauczyciela i admina
db/              indeksy, triggery, demo, diagram
```

Reset bazy:

```bash
docker exec -it usos-pg psql -U postgres -c "DROP DATABASE mini_usos" -c "CREATE DATABASE mini_usos"
python -m app.seed
```
