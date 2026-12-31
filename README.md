# Why NYC construction runs late

Tracks New York City's capital projects (parks, precincts, bridges, water mains) through 11 public
reports from May 2023 to September 2026. It answers three questions:

1. **How often** do projects slip, and which kinds slip most?
2. **Why**, in the city's own stated reasons?
3. **Which ones are most likely** to slip, or grow in cost, over the next year?

Open `docs/index.html` in a browser to explore the dashboard.

## What I found

- **60%** of 2,321 projects now finish 90+ days later than their first forecast. **39%** are more than a year later.
- **47%** of 5,615 budgets grew by more than 10%.
- **Nearly half (48%)** of explained delays come from the city's own decisions: changed designs or budget limits.
- **Parks are different.** They slip least often (42%), and their top reason is waiting on permits.
- **A third** of delays have no reason on file.

## How good are the predictions?

Tested on three past reports the model had not seen, using only what was known on each date.

| Over the next year | Predictions tested | Model AUC | Simple guess | Riskiest 10% that came true | All projects |
|---|---|---|---|---|---|
| Finish date slips 90+ days | 4,680 | **0.75** | 0.67 | 79% | 49% |
| Budget grows 10%+ | 13,580 | **0.70** | 0.64 | 26% | 12% |

AUC is how often the model ranks a project that slipped above one that didn't. 0.5 is a coin flip.
The simple guess is the usual rate for that agency and phase. Delays are predicted fairly well.
Budget growth is much harder.

## Run it

```
pip install -r requirements.txt
python download.py    # get the data from NYC Open Data (about 32 MB)
python build_db.py    # clean it into a SQLite database
python model.py       # train, test, and predict
python analysis.py    # run the SQL and build the dashboard
python reconcile.py   # list places where the city's files disagree
python -m pytest      # 16 tests
```

## Files

| File | What it does |
|---|---|
| `labels.py` | groups the city's reasons and project categories |
| `build_db.py` | cleans the data and builds the database |
| `reconcile.py` | checks the three source files against each other |
| `.github/workflows/` | runs the tests on every change, then publishes the dashboard |
| `queries/` | the SQL behind the findings |
| `model.py` | the prediction model and its tests |
| `analysis.py` | runs the SQL and builds the dashboard |
| `data/out/` | results as CSV files, ready for Power BI |

## Limits

- "Late" is measured from the first forecast in these reports. Many projects had already slipped before May 2023.
- Budget growth is not always an overrun. The first budget on file is sometimes only for design.
- Reasons are a fixed list chosen by each agency, and were first published in January 2024.
- Some projects move together. Many police precinct projects, for example, share one schedule.
- Project types are my own grouping of the city's roughly 100 budget categories.

Data: NYC Open Data, [schedule](https://data.cityofnewyork.us/d/95tx-snak), [budget](https://data.cityofnewyork.us/d/qj5n-h5qp),
[project details](https://data.cityofnewyork.us/d/fb86-vt7u). The code was built with AI assistance from Claude.
