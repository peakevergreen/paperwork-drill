# Contributing

Start with `make test`. The scorer needs no packages, accounts, or network.

- Every clinic, person, pet, address, phone number and lot number in a record must be invented. Use `555-01xx` phone numbers.
- Never add a real vaccination record, invoice, or any customer's document to this repository or to an issue, even with names blacked out.
- Every made-up record keeps its footer: "Made-up record for software testing. Not a real veterinary document."
- A new record needs its answers in `records/answer_key.json`, a booking in `records/cases.json`, and a test that still passes.
- The pass rules in `paperworkdrill/rules.py` and the prompts in `paperworkdrill/extract.py` were fixed before the first run. Change them only with a new results folder, never to rescue a published result.
- Run `make test` and `make lint` before opening a pull request.
