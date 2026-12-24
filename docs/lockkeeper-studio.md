# Lockkeeper studio view (first slice)

A read-only canal page over real estate state. It is a viewer only: no write route, no merge or deploy authority, and no token that can write.

## What is real

| Element | Source |
|---|---|
| Weather (fair, storm, fog) | atlas-notify `GET /notify/status` |
| Boats | Open pull requests by AtlasReaper311, placed in a lock from GitHub check runs |
| Drawer | atlas-notify `GET /notify/drawer`, fixed entries hidden |
| Recent events | atlas-notify `GET /notify/recent` |
| Deploys | The same atlas-notify feed, filtered to deploy events. A deploy notify never saw is missing |
| Incidents | atlas-blackbox `GET /blackbox/incidents` |
| Model promotion coverage | `policy/model-promotion-coverage.json` on atlas-infra main: declared eval case files and promotion records per capability. Not test results |

A source that cannot be read becomes fog, never a failure.

## What is not connected

Night Shift crew status (no engine repo or feed exists), model eval run results (the eval harness is private with no public feed), and deploy workflow runs (deploys come from the notify feed). The page lists these under "Not connected yet". Nothing is drawn for them.

## Run it on SPECULAR-CORE

```
python3 scripts/lockkeeper/server.py --host <tailscale-ip> --port 8787
```

Binding every interface is refused unless `--allow-any-interface` is given. Open `http://<tailscale-ip>:8787/` from a device on the tailnet.

Optional environment:

- To pick up a new version, pull atlas-infra main in the checkout and restart the scheduled task that runs `server.py`. Nothing else changes.
- `LOCKKEEPER_GITHUB_TOKEN`: a read-only fine-grained token so private repositories show. Without it only public repositories appear. Enter it interactively, never in a file in the repository.
- `LOCKKEEPER_NOTIFY_BASE`: overrides `https://api.atlas-systems.uk`.

## Tests

```
cd scripts/tests
python3 -m unittest test_lockkeeper_studio
```

## Location decision

The code lives in atlas-infra under `scripts/lockkeeper/` so it needs no new repository. It can move to its own repository once the crew feed exists. The page is served from Core over Tailscale, not from the public site.
