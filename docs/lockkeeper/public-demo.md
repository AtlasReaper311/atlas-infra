# Lock house public demo

A public, clearly labelled copy of the lock house that runs on made-up data. It is built from the real page code, so the
art stays in step with the live house. Nothing here is deployed by this repository.

## Build

```
python3 scripts/lockkeeper/public_house.py --out build/public-house            # folder of static files
python3 scripts/lockkeeper/public_house.py --out build/public-house --single   # one self-contained index.html
```

The output is plain HTML, CSS and JavaScript with no framework and no network request.

## What the public page leaves out

- The owner's private pages: `home.js`, `secrets.js`, `focus.js`, `morning.js`, `memories.js` and the private drawing (`atlas.js`).
  `scripts/lockkeeper/public/stubs.js` stands in for the few functions other scripts call.
- Every live read. The page is forced into demo mode and `fetch("api/...")` is replaced by a rejection.
- Private repository names, machine names and wording. The example crates use public repositories only.
- Home or away, music, gaming, Ramone's mood or activity, weather and location. Weather stays a clear sky. The moon is worked out from the date.

## Guards

- Every script named in `static/index.html` must be classified in `public_house.py` as shared or private. A new script fails the build until someone decides.
- Every text patch must match. If upstream code moves a private string out of reach, the build fails.
- `scripts/tests/test_lockkeeper_public_house.py` builds both outputs and fails on a private word, a non-public repository name,
  an address, a path, a key-like string, anything that could reach a network, or a private file.

## Adding a page to the house

Add it to `SHARED` only if it shows no private signal. Otherwise add it to `PRIVATE` and give `stubs.js` the functions other scripts call.
