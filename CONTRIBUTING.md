# Contributing

## Languages

Circadian Layers ships in seven languages: English (`en`, reference), French
(`fr`), German (`de`), Spanish (`es`), Portuguese (`pt`), Indonesian (`id`) and Basque (`eu`).

Every pull request that adds or changes something visible must, in **all seven
languages**:

1. update `custom_components/circadian_layers/translations/<lang>.json`
   (English is the reference: add the key there first);
2. update the user guide `docs/user-guide/<lang>.md` (same headings, same tables,
   same figures as the English guide).

The tests enforce it:

- `tests/test_translations.py`: same keys in every language, no empty label,
  same placeholders, and a label for every engine value (decision reasons,
  phases, layers, room usages);
- `tests/test_docs.py`: a guide per language with the same headings, paragraphs,
  list items, quoted identifiers and table figures as the English one, and default values that match
  `engine/defaults.py`.

## Checks

```bash
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
```

## Workflow

One branch per feature, then a pull request reviewed before merge. Never push to
`main` directly.
