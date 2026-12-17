# eval-fake: source of the shared fake host

Each skill's eval image is built from that skill's folder only, so every skill keeps real copies of
these files in `skills/<skill>/evals/environment/fake/`. This folder is the one place to edit them.

1. Edit the file here.
2. Copy it to each skill that holds it (the `REQUIRED` table in `tests/test_shared_copies.py` lists
   which skill needs which file).
3. Commit the source and the copies together.

`fake/tests/test_shared_copies.py` fails when a copy differs from this source. Skill-only files
(`fake_ssh.py`, `world.json`, fixtures) stay in their skill.
