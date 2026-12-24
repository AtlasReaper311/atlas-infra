#!/bin/bash
# Installs the lock house watchdog and updater on Specular Forge. Run on Forge, one step at a time.
# Needs Atlas's approval of the draft PR first. Nothing here touches Core, Cloudflare or any provider.
set -eu

REPO=/home/atlas/atlas-infra

# PART 0: the code must already be on Forge (the updater cannot install itself the first time)
# STEP 1: pull main (after the PR is merged), then check you can see the new files
git -C "$REPO" pull --ff-only
ls "$REPO/scripts/lockkeeper/watchdog.py" "$REPO/scripts/lockkeeper/updater.py"

# PART 1: dry runs (change nothing, print what they would do)
# STEP 2: watchdog dry run
python3 "$REPO/scripts/lockkeeper/watchdog.py" --host 100.85.6.55 --systemd-unit lockkeeper
# STEP 3: updater dry run
python3 "$REPO/scripts/lockkeeper/updater.py" --repo "$REPO" --host 100.85.6.55 --systemd-unit lockkeeper

# PART 2: give the page a state folder, and the one sudo rule
# STEP 4: validate the sudoers file before installing it
sudo visudo -cf "$REPO/scripts/lockkeeper/systemd/lockkeeper-ops.sudoers"
# STEP 5: install it
sudo install -m 0440 "$REPO/scripts/lockkeeper/systemd/lockkeeper-ops.sudoers" /etc/sudoers.d/lockkeeper-ops
# STEP 6: drop-in for the page unit, then restart the page once so it picks it up
sudo mkdir -p /etc/systemd/system/lockkeeper.service.d
sudo install -m 0644 "$REPO/scripts/lockkeeper/systemd/lockkeeper-state.conf" /etc/systemd/system/lockkeeper.service.d/state.conf
sudo systemctl daemon-reload
sudo systemctl restart lockkeeper.service
# STEP 7: check the page answers and has a health light
curl -s http://100.85.6.55:8787/api/health | head -c 400; echo

# PART 3: timers
# STEP 8: install the units
for f in lockkeeper-watchdog.service lockkeeper-watchdog.timer lockkeeper-update.service lockkeeper-update.timer; do
  sudo install -m 0644 "$REPO/scripts/lockkeeper/systemd/$f" "/etc/systemd/system/$f"
done
sudo systemctl daemon-reload
# STEP 9: start them
sudo systemctl enable --now lockkeeper-watchdog.timer lockkeeper-update.timer
systemctl list-timers 'lockkeeper-*' --no-pager

# ROLLBACK (removes only what this script added; the page itself keeps running):
#   sudo systemctl disable --now lockkeeper-watchdog.timer lockkeeper-update.timer
#   sudo rm -f /etc/systemd/system/lockkeeper-watchdog.* /etc/systemd/system/lockkeeper-update.* /etc/sudoers.d/lockkeeper-ops
#   sudo rm -rf /etc/systemd/system/lockkeeper.service.d
#   sudo systemctl daemon-reload && sudo systemctl restart lockkeeper.service
