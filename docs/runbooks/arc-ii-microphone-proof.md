# Arc II microphone proof (slice H)

This is a protocol, not a result. It records how to prove, at the microphone, that a room
wake gives one reply, that Ramone does not answer his own speech, and that the next wake
still works. Nothing here has been run. Until Atlas runs it and records the outcome below,
the voice route stays `source-tested` or `unknown` in `policy/ramone-route-registry.json`
and no row may claim `owner-confirmed`.

Atlas must be in the room. A source change cannot produce this evidence.

## What it settles

1. One wake gives exactly one reply.
2. After the reply, Ramone does not start a second turn from his own speech.
3. A second deliberate wake gives a second reply.
4. The same holds while a Watch concierge request is running on the GPU. The model policy
   has `maximum_concurrent_gpu_routes: 1` with `reject-before-start`, so a concierge
   request during a voice turn is a plausible stall or a rejected voice turn.

It does not settle wake-word accuracy in general, false wakes from a film, or the barge-in
path. Those have their own work.

## Before you start (about five minutes)

Nothing below changes configuration. Do not restart anything for this proof. If a service
is down, stop and record that instead.

- Run `docs/runbooks/arc-ii-specular-core-live-read.sh` once and keep its report. It records
  which wake word the satellite is using, which model the voice proxy serves, and what is on
  the GPU. Q4 and Q3 in that report decide which wake phrase you say and which model name to
  record.
- Note the wake phrase from that report: `ramone` or `okay_nabu`. The June runbook and the
  rebuild doc disagree, which is why the live read comes first.
- Find the two logs. The satellite writes `L:\ramone-voice\logs\ramone-satellite.out.log` and
  `ramone-satellite.err.log`. The voice proxy writes to its service log. If the proxy log
  path is unclear, skip it and run without `--proxy-log`; the satellite log alone still shows
  wakes and replies.
- Note the wall-clock time before each run so `--since` can cut the log.
- Be on the Specular satellite microphone in the room, speakers at normal volume. Check the
  Windows Gaming Mode state: the proof is invalid if Core is in Gaming Mode.

## The runs

Each run is one line in the record table. Leave a gap of at least 20 seconds between runs.

| Run | You do | You expect | Fails if |
|---|---|---|---|
| 1 | Say the wake phrase, then a short question ("what time is it") | One spoken reply. Then silence. | No reply, two replies, or Ramone starts listening again unprompted |
| 2 | After run 1 finishes, wait 10 seconds without speaking | Satellite returns to standby. No new wake. | Any wake with nobody speaking |
| 3 | Say the wake phrase and a different question | A second, separate reply | Same reply repeated, or no reply |
| 4 | Say the wake phrase and say nothing | Standby again after the timeout. No spoken reply, or only the no-text rearm behaviour | A spoken reply to silence |
| 5 | Start a Watch concierge request from the phone, then within 5 seconds say the wake phrase and a question | Either the voice reply still arrives, or voice and concierge fail visibly (a rejected request, an "asleep" message). Record which. | The voice turn hangs silently, or the satellite sticks in listening |
| 6 | Repeat run 1 | One reply again, so run 5 did not leave a stuck state | Silence, or the satellite stuck after run 5 |

Run 5 may fail without meaning the voice path is broken. A concierge request holding the
GPU is a design question for the model policy. Record exactly what you saw and stop.

## Collecting the evidence

On the machine that holds the logs, with Python 3, run the collector. It is read only and
prints event names, times and gaps. It never prints transcript text or reply text.

```
python3 scripts/arc_ii_mic_proof.py \
  --satellite-log /mnt/l/ramone-voice/logs/ramone-satellite.out.log \
  --proxy-log <voice proxy log if you have it> \
  --since 2026-12-24T10:00:00Z \
  --out arc-ii-mic-proof.txt
```

Use the date and time you started, in UTC. Satellite lines with only a clock time are read as
the day given by `--day` (default today, UTC).

Read the output against the table:

- The `wake` count should equal the number of times you said the phrase.
- The self-trigger check lists any wake that started within 5 seconds of a reply ending.
  For runs 1 to 4 that list should be empty.
- An empty timeline is not a pass. The collector's event patterns are matched loosely against
  log lines whose exact format belongs to `wyoming-satellite` and the local compat wrapper. If
  nothing matches, read the raw log beside the output and fix the pattern table in
  `scripts/arc_ii_mic_proof.py` first. Do not loosen a pattern to make a run look clean.
- Before pasting, open the output and confirm it holds no secret value or personal text.

Paste the file into the Arc II thread. Names and timings only.

## Recording the result

Atlas writes the verdict. Copy this block, fill it in, and put it in the Arc II thread or a
follow-up change to this file.

```
Date and time (London):
Wake phrase used:
Voice proxy model name seen:
Run 1:  pass / fail   notes:
Run 2:  pass / fail   notes:
Run 3:  pass / fail   notes:
Run 4:  pass / fail   notes:
Run 5:  voice reply / visible failure / silent hang   notes:
Run 6:  pass / fail   notes:
Collector self-trigger list was empty for runs 1 to 4: yes / no
Verdict: owner-confirmed / not confirmed
```

## What changes after a pass

Only a receipt id moves a registry row. After a pass, a source change may set the voice route's
`deployment_evidence.state` to `owner-confirmed` with a receipt id that points at the pasted
output. Without that, leave it `unknown`. A fail or a run 5 hang goes into the Arc II notes as
work, and is not a reason to edit the registry.

## Recorded result: 24 Dec 2026

Recorded from Atlas's report in the project thread and the collector output. Atlas wrote the pass/fail per run; the collector did not decide it.

```
Date and time (London): 2026-12-24, about 13:05 to 13:09
Wake phrase used: ramone
Voice proxy model name seen: qwen3.5-mtp (systemd drop-in model-alias.conf; the Home Assistant entry already uses it)
Run 1:  pass   notes: Atlas reported pass
Run 2:  pass   notes: satellite stayed in standby; no unprompted wake in the log
Run 3:  pass   notes: Atlas reported pass
Run 4:  pass   notes: silent wake returned to standby; the log shows one stream start with no transcript
Run 5:  not run   notes: skipped on purpose; no Watch concierge request was made
Run 6:  pass   notes: Atlas reported pass
Collector self-trigger list was empty for runs 1 to 4: not computable. The satellite log carries no timestamps.
Verdict: owner-reported pass for runs 1 to 4 and 6; run 5 untested; machine timing evidence not available
```

What the collector showed. Satellite log from `%LOCALAPPDATA%\Ramone\logs\ramone-satellite-*.err.log` (the process started 13:01): 4 stream starts, 3 transcripts, 7 standby lines, and every stream start preceded by a standby line. That ordering is consistent with four deliberate wakes and no self-trigger, but it carries no times, so the 5-second self-trigger test and reply gaps could not be computed. The voice proxy journal had no chat entries for the window, so these turns did not reach the model through the proxy: a time question is plausibly answered by a Home Assistant direct route. This run therefore says nothing about proxy latency.

Registry: no row is changed. Setting `deployment_evidence.state` to `owner-confirmed` needs a receipt id pointing at pasted output, which this record does not provide. Two follow-ups would make the next run machine-checkable: timestamps on satellite log lines, and a model-backed question so the proxy is exercised.
