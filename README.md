# GI2iTeste

Python exercises and a persistent SQLite-backed key-value store with compaction.

## Project contents

- `1 - exercicio/`: progress-state implementation, tests, and an HTML test report.
- `2 - exercicio/`: `CompactDB`, its automated tests, and an English technical report.

## Requirements

Python 3.10 or later. The code uses only the Python standard library.

## Run the tests

From the repository root:

```bash
python3 -m unittest discover -s "1 - exercicio" -v
python3 -m unittest discover -s "2 - exercicio" -v
```

## Read the report

[Open the HTML technical report](2%20-%20exercicio/relatorio.html) for
implementation details, usage examples, test coverage, execution instructions,
and known limitations.

To view the report as a web page locally, open
`2 - exercicio/relatorio.html` in your browser or use your IDE's preview. IDE
preview addresses such as `http://localhost:63342/...` only work on the
computer running that IDE; they are not public links.
