# ForestForYou

Miškų investicinio vertinimo platforma: Lietuvos teritorija padalijama į langelius, kiekvienam
apskaičiuojamas investicinis indeksas (0–1), o naudotojas žemėlapyje pats reguliuoja kriterijų
svorius.

Tai demonstracinė versija: dalis apsaugų (mokėjimo tikrinimas serveryje, žemėlapio API prieigos
kontrolė ir pan.) sąmoningai supaprastintos.

## Architektūra

| Dalis       | Technologijos                         | Aplankas                        |
| ----------- | ------------------------------------- | ------------------------------- |
| Analizė     | GeoPandas, Shapely, pyogrio           | `backend/app/services/pipeline` |
| API         | FastAPI, SQLAlchemy, PostgreSQL + GIS | `backend/app`                   |
| Naudotojams | React, Vite, Leaflet                  | `frontend`                      |

Duomenų kelias: GIS sluoksniai (`data/raw`) → `scripts/run_analysis.py` → Parquet plytelės
(`data/processed`) → `scripts/import_to_postgis.py` → `forest_cells` lentelė → API → žemėlapis.

```
backend/app
├── main.py              programos sukūrimas ir fono užduotys
├── config.py            visi aplinkos kintamieji ir keliai
├── database.py          prisijungimas prie DB
├── db_migrations.py     senesnių DB atnaujinimas paleidžiant programą
├── models.py            naudotojai ir įsigyti planai
├── forest_cells.py      langelio atributai (bendri analizei, importui ir API)
├── api/                 maršrutai
└── services/
    ├── scoring.py       indekso formulė, svoriai ir klasių ribos
    ├── query_service.py žemėlapio užklausos
    ├── plan_service.py  planai ir jų galiojimas
    └── pipeline/        GIS analizė

frontend/src
├── pages/               puslapiai
├── components/          bendri komponentai
├── features/            auth, map ir plans logika
├── services/            API ir localStorage
├── i18n/                LT ir EN tekstai
└── styles/              bendri stiliai ir spalvų kintamieji
```

## Paleidimas

Reikia Python 3.11+, Node.js 22+ ir PostgreSQL su PostGIS.

### 1. Duomenų bazė

```bash
docker compose up -d
```

Arba naudokite savo PostgreSQL. Prisijungimas nurodomas `DATABASE_URL` kintamuoju.

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux / macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env          # Linux / macOS: cp .env.example .env
uvicorn app.main:app --reload
```

### 3. Frontend

```bash
cd frontend
npm ci
npm run dev
```

Kūrimo serveris `/api` užklausas persiunčia į `http://localhost:8000` (kitą adresą galima nurodyti
kintamuoju `API_PROXY_TARGET`) ir, kaip ir gamybinis serveris, nuima `/api` priešdėlį.

### 4. Duomenys

Greičiausias būdas – įkelti paruoštus žemėlapio langelius iš kitos duomenų bazės kopijos.
Kopiją (`pg_dump` arba pgAdmin SQL failą su `INSERT` sakiniais) įdėkite į `data/forestdb.sql`.
Aplankas `data/` į git nekeliamas.

```bash
cd backend
python scripts/load_forest_cells.py --dry-run   # parodo, kas bus įkelta
python scripts/load_forest_cells.py             # pakeičia forest_cells lentelę
```

Įkeliama tik `forest_cells` lentelė; naudotojai, planai ir mokėjimai iš kopijos praleidžiami,
todėl lokalios paskyros lieka. Trūkstamos apskritys užpildomos pagal savivaldybę. Kitas failas
nurodomas argumentu: `python scripts/load_forest_cells.py kelias/iki/kopijos.sql`.

Duomenis taip pat galima sugeneruoti patiems iš GIS sluoksnių. Jie į git nekeliami, keliai ir
sluoksnių pavadinimai – `backend/app/config.py`.

```bash
cd backend
python scripts/list_layers.py            # patikrinti šaltinius
python scripts/run_analysis.py detail    # coarse | detail | both
python scripts/check_tiles.py detail
python scripts/import_to_postgis.py      # iš naujo sukuria forest_cells lentelę
```

### Savivaldybės, apskritys ir miško tipai be pilnos analizės

Jei langeliai jau yra duomenų bazėje, bet be šių atributų (pvz., įkelti iš senos kopijos),
juos galima priskirti atskirai. Taisyklė ta pati kaip analizėje: kiekvienam langeliui priskiriama
reikšmė, su kuria jis persidengia didžiausiu plotu.

- Savivaldybių ribos – Registrų centras, [data.gov.lt/datasets/1345](https://data.gov.lt/datasets/1345/)
  (CC BY 4.0). Pavadinimai („Kauno rajono savivaldybė“, „Alytaus miesto“ ir pan.) suderinami
  automatiškai, apskritis nustatoma pagal savivaldybę.
- Miško tipai – CORINE Land Cover 2018 (`V2020_20u1`), [Copernicus](https://land.copernicus.eu/en/products/corine-land-cover/clc2018).
  Naudojami kodai 311, 312 ir 313.

```bash
cd backend
python scripts/enrich_forest_cells.py --municipalities savivaldybes.json --clc clc2018.gpkg --dry-run
python scripts/enrich_forest_cells.py --municipalities savivaldybes.json --clc clc2018.gpkg
```

Tinka bet kuris GDAL palaikomas formatas. Jei skriptas neranda pavadinimo lauko, nurodykite jį
`--municipality-field`; jei CORINE faile keli sluoksniai – `--clc-layer`.

## Indeksas

1. Tinkleliai: `coarse` (1500 m) ir `detail` (300 m). Paliekami langeliai, kuriuose miško ≥ 20 %.
2. **Ribojimai** = (Natura 2000 indeksas + VMT indeksas) / 2, kur VMT indeksas =
   0,4 · miško dalis + 0,2 · nevalstybinė dalis + 0,4 · miškų grupės.
3. **Dirvožemis** = 0,4 · tekstūra + 0,2 · pH + 0,2 · reljefas + 0,2 · akmenuotumas.
4. **Keliai** = 1 / (1 + atstumas iki valstybinio kelio / 1500 m).
5. Kiekvienas rodiklis paryškinamas: `x^((1 − x) · k)`, k = 10 (dirvožemiui 5).
6. **Galutinis indeksas** = wR · R^1,8 + wS · S^1,25 + wK · K^1,15 (numatyti svoriai 40/30/30).
   Jei R < 0,35, rezultatas dalijamas per pusę.

Plytelės dydis turi būti langelio dydžio kartotinis; kitaip jis automatiškai padidinamas.

## Testai ir kodo stilius

```bash
python -m pytest                 # iš repozitorijos šaknies

cd backend
ruff check . && ruff format --check .

cd frontend
npm test
npm run lint
npm run format:check
```

Tie patys patikrinimai vykdomi GitHub Actions prieš diegiant.

## Migracijos

Naudotojų lentelė atnaujinama automatiškai (`app/db_migrations.py`). `backend/migrations` SQL failai
vykdomi rankiniu būdu; `002` prideda indeksą jau importuotiems duomenims.

## Diegimas

Diegiama automatiškai per GitHub Actions (`.github/workflows/deploy.yml`).

| Įvykis                | Kas vyksta                               |
| --------------------- | ---------------------------------------- |
| Push į `Registration` | Tik patikrinimai                         |
| Push į `main`         | Patikrinimai, o jiems praėjus – diegimas |
| Push į kitą šaką      | Nieko                                    |
| Pull request į `main` | Tik patikrinimai, rezultatas rodomas PR  |

Patikrinimai: frontend lint, formatavimas, testai ir build; API kelių patikra (`src` neturi būti
`localhost:8000` ir `/api/api`); backend Ruff, importo patikra ir `pytest`. Jei bent vienas
nepraeina, diegimas nevykdomas.

Diegimas prisijungia prie serverio per SSH ir paleidžia `/srv/MISKO-PRODUKTAS/deploy.sh`.
Šis skriptas laikomas serveryje, į repozitoriją jis neįtrauktas, todėl čia neaprašytas.

### GitHub paslaptys

`Settings → Secrets and variables → Actions`:

| Paslaptis        | Reikšmė                                       |
| ---------------- | --------------------------------------------- |
| `SERVER_HOST`    | Serverio adresas                              |
| `SERVER_USER`    | Naudotojas, kurio vardu paleidžiamas skriptas |
| `SERVER_SSH_KEY` | Privatus SSH raktas šiam naudotojui           |

### Serverio reikalavimai

- **Python 3.11 arba naujesnis** ir PostgreSQL su PostGIS; jei frontend build'inamas serveryje,
  ir Node.js 22 arba naujesnis.
- Po kiekvieno atnaujinimo įdiegiamos priklausomybės (`pip install -r backend/requirements.txt`,
  frontend – `npm ci`), nes versijos fiksuotos ir gali keistis.
- Backend paleidžiamas iš `backend` aplanko: `uvicorn app.main:app`.
- Frontend: `npm run build`, o `frontend/dist` turinį aptarnauja interneto serveris.
- Interneto serveris `/api/...` užklausas persiunčia į backend'ą **be** `/api` priešdėlio
  (pvz., `/api/grid` → `/grid`, `/api/api/user-plans` → `/api/user-plans`).

### Aplinkos kintamieji

Backend (`backend/.env`, pavyzdys – `backend/.env.example`):

| Kintamasis          | Paskirtis                                                   |
| ------------------- | ----------------------------------------------------------- |
| `DATABASE_URL`      | Duomenų bazė. Jei nenurodyta, naudojamas `app/db_config.py` |
| `SECRET_KEY`        | Prisijungimo žetonų parašas, būtina pakeisti                |
| `FRONTEND_URL`      | Adresas slaptažodžio atkūrimo laiškų nuorodose              |
| `STRIPE_SECRET_KEY` | Stripe mokėjimai                                            |
| `BREVO_API_KEY`     | Slaptažodžio atkūrimo laiškai                               |

Naudotojai, planai ir žemėlapio langeliai (`forest_cells`) skaitomi iš tos pačios `DATABASE_URL`
bazės.

Frontend kintamieji įrašomi į build'ą, todėl turi būti nustatyti prieš `npm run build`
(`frontend/.env.local`, pavyzdys – `frontend/.env.example`):

| Kintamasis                    | Paskirtis                     |
| ----------------------------- | ----------------------------- |
| `VITE_STRIPE_PUBLISHABLE_KEY` | Be jo mokėjimo forma nerodoma |
| `VITE_API_URL`                | Nebūtinas, numatyta `/api`    |

### Po diegimo (pagal poreikį)

- Indeksas apskričių filtrui:
  `psql "$DATABASE_URL" -f backend/migrations/002_forest_cells_county_index.sql`.
- Jei langeliai neturi savivaldybių ar miško tipų – `scripts/enrich_forest_cells.py`
  (žr. „Duomenys“).
- Pasikeitus analizei, duomenis reikia perskaičiuoti: `run_analysis.py` → `import_to_postgis.py`.
