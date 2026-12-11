Search the legal knowledge base and return matching laws.

Run the following command and display the results:

```bash
uv run python -m src.query.search $ARGUMENTS
```

You can pass flags like `--country es`, `--rank ley`, `--n 10`.
Example: `/search housing rights --country es --n 10`

Display results clearly showing: law identifier and article, title, jurisdiction, status (flag anything not in force), last-updated date, a text excerpt, and the official link. Results are listed best first; the `Score` is a rank-fusion score (about 0.005–0.035), not a percentage or similarity, so show the order and do not describe a low number as a weak match.
