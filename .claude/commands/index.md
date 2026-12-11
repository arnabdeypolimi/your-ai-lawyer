Build or update the vector search index for the legal knowledge base.

Run the following command:

```bash
uv run python -m src.indexer.embed $ARGUMENTS
```

Default usage: `/index` indexes Spain (es) compiled notes and raw law chunks.
Pass `--country fr` for another country, or `--compiled-only` / `--raw-only` to index a subset.
Every run (including `--compiled-only`) rebuilds the BM25 keyword index (`data/bm25/`) from both collections, about 2 minutes for Spain; `--keyword-only` rebuilds just that.

If the command stops because a collection "was built with the old English embedding model", tell the user the
choice: `--rebuild` re-embeds everything with the multilingual model (several hours for Spain), or
`uv run python -m src.indexer.fetch --force` downloads a prebuilt index (it refuses one built with the old model before downloading, and then only `--rebuild` is left). Do not run `--rebuild` without asking; it cannot be combined with `--compiled-only`, `--raw-only` or `--keyword-only`.

Report how many documents were indexed in the `compiled` and `raw_chunks` collections and the keyword index.
