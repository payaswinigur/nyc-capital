# Make it yours

Claude wrote the first version. Do these before it goes on your resume.

1. **Run it** from start to finish and check you get the same numbers as the README.
2. **Rewrite one query.** Open `queries/project_summary.sql`, explain each part out loud, then write your own
   query for a new question, such as which borough waits longest on permits.
3. **Build a Power BI page** from `data/out/project_summary.csv` and `data/out/delays.csv`.
   On a Mac, use Power BI in the browser or a school computer, since the desktop app is Windows only.
4. **Check my groupings** in `labels.py`. Should permits count as "waiting on others" when many come from
   city agencies? Decide, change it if you disagree, and be ready to say why.
5. **Look into one project** from the risk table. Search the news and see whether the prediction makes sense.

## Questions you should be able to answer

- Why train only on reports at least a year older than the one being tested?
- What went wrong when recent projects were included before a full year had passed? (They looked less late.)
- What does AUC mean, and why compare against a simple guess?
- Why is budget growth harder to predict than delay?
- Why might a budget grow without anyone overspending?
- Why use the median instead of the average for days late?
- What did Claude write, and what did you change?
