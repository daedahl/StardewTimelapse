#! /bin/bash
set -e

SAVENAME="$1"

systemctl --user stop sdv-backup@"$1".path
cd ~/.config/StardewValley/Saves/$SAVENAME
sleep 2
xmllint -format -recover SaveGameInfo | sponge SaveGameInfo
xmllint -format -recover "$1" | sponge "$1"
DAYSPLAYED=$(xmlstarlet sel -t -v Farmer/stats/daysPlayed SaveGameInfo)
YEAR=$(( DAYSPLAYED / 112 ))
JULIAN=$(( DAYSPLAYED - (112 * YEAR) ))
SEASON=(Spring Summer Fall Winter)
MONTH=$(( JULIAN / 28 ))
DAY=$(( JULIAN - (28 * MONTH) ))
if [ $DAY == 0 ]
then
  DAY=28
  MONTH=$(( MONTH - 1 ))
fi
if [ $JULIAN == 0 ]
then
  YEAR=$(( YEAR - 1 ))
fi

sleep 2
git commit -a -m "$DAYSPLAYED: Day $DAY of ${SEASON[MONTH]}, Year $(( YEAR + 1 ))"
systemctl --user start sdv-backup@"$1".path
