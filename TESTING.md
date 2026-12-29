# Testing

CI runs:
- `python -m compileall -q ...`
- `python -m unittest discover -s tests -v` (VodaPKG + VodaUI OS model tests)
- repo/kernel config validation scripts

Hardware/emulation tests requiring target drivers are marked blocked/untested.
