# Save Backup System

Automatic git-backed save backups for Stardew Valley on Linux. Every in-game save triggers a systemd watcher that formats the XML, computes the in-game date, and creates a git commit. This commit history is what StardewTimelapse iterates to produce the timelapse.

Based on a solution by **u/DamnThatsLaser** — [Savegame backups under Linux using git](https://www.reddit.com/r/StardewValley/comments/ai2qxv/savegame_backups_under_linux_using_git/) (WTFPL).

## Requirements

- `xmllint` (from `libxml2-utils`)
- `xmlstarlet`
- `moreutils` (for `sponge`)
- `git`

```bash
sudo apt install -y libxml2-utils xmlstarlet moreutils git
```

## Setup

### 1. Install the systemd units

Copy the path and service units to your user systemd directory:

```bash
mkdir -p ~/.config/systemd/user
cp sdv-backup@.path sdv-backup@.service ~/.config/systemd/user/
```

### 2. Install the backup script

```bash
cp sdv-backup.sh ~/.config/StardewValley/Saves/sdv-backup.sh
chmod +x ~/.config/StardewValley/Saves/sdv-backup.sh
```

### 3. Initialize git in your save directory

Replace `YourFarm_123456789` with your actual save folder name:

```bash
cd ~/.config/StardewValley/Saves/YourFarm_123456789/
xmllint -format -recover SaveGameInfo | sponge SaveGameInfo
xmllint -format -recover YourFarm_123456789 | sponge YourFarm_123456789
git init
git add YourFarm_123456789 SaveGameInfo
git commit -m "1: Day 1 of Spring, Year 1"
```

### 4. Enable the watcher

```bash
systemctl --user enable --now sdv-backup@YourFarm_123456789.path
```

The system will now auto-commit on every save. Each commit message contains the in-game date (e.g., `28: Day 28 of Spring, Year 1`).

## Recovery

To roll back to a previous save:

```bash
systemctl --user stop sdv-backup@YourFarm_123456789.path
cd ~/.config/StardewValley/Saves/YourFarm_123456789/
git log --oneline          # find the commit to restore
git reset --hard <commit>
systemctl --user start sdv-backup@YourFarm_123456789.path
```

## Modifications from the original

- Changed from `sh` to `bash` to support arrays for season names
- Added date calculation logic for descriptive commit messages
- Added `.gitignore` for `*_old` backup files
