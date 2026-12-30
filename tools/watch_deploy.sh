#!/bin/bash
# Watches the newest maeen-media Pages deploy until it ends (7 to 17 min). Must print "success". Run it in the background.
R=repos/MaeenRecitations/maeen-media/actions/runs
id=${1:-$(gh api "$R?per_page=5&event=dynamic" --jq ".workflow_runs[0].id // empty")}
[ -n "$id" ] || { echo "no deploy found"; exit 1; }
for n in $(seq 60); do
  s=$(gh api "$R/$id" --jq '.status+" "+(.conclusion//"-")+" "+.head_sha[0:7]'); [[ $s == completed* ]] && { echo "$id $s"; [[ $s == *success* ]]; exit; }; sleep 25
done; echo "$id still $s"; exit 1
# failed: gh api -X POST repos/MaeenRecitations/maeen-media/actions/runs/<id>/rerun-failed-jobs
