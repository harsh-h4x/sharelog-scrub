# Contributing to ShareLog Scrub

Small, focused contributions are welcome: documentation, synthetic tests, accessibility-friendly error text, packaging and predictable rule behavior.

1. Discuss your suggestion in [Discussions](https://github.com/harsh-h4x/sharelog-scrub/discussions), or open an issue with a synthetic example.
2. Fork the repository and make a small branch.
3. From the checkout use Python 3.11+ and run `python -m pip install -e .` then `python -m unittest discover -s tests -v`.
4. Add a regression test or documentation example, and explain actual results and untested cases in the PR.

Never submit original logs, customer records, credentials, filenames containing names or real literal configurations. Do not expand this tool into a host scanner, system log editor or universal sensitive-data detector. Keep the public API predictable and the CLI non-destructive.
