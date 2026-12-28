#!/usr/bin/env bash
# "Deploy, Test, Capture, Teardown": run AFTER screenshots/logs/video are captured.
#   export RG="<your resource group>"; export SUFFIX="<your suffix>"; bash azure_teardown.sh
set -uo pipefail
: "${RG:?export RG first}"; : "${SUFFIX:?export SUFFIX first}"
az extension add --name stream-analytics -y >/dev/null 2>&1
ASA_RG=$(az resource list --resource-type Microsoft.StreamAnalytics/streamingjobs --query "[?name=='asa-bda-$SUFFIX'].resourceGroup | [0]" -o tsv)
az stream-analytics job stop -g "${ASA_RG:-$RG}" -n "asa-bda-$SUFFIX" || true     # stop hourly billing
az eventhubs namespace delete -g "$RG" -n "ehns-bda-$SUFFIX" || true   # per-hour billing -> delete
az extension add --name ml -y >/dev/null 2>&1
az ml compute delete --name cpu-cluster -g "$RG" -w "mlw-bda-$SUFFIX" --yes || true
echo "Kept (cheap/free): ADLS storage, Cosmos serverless, Function App, Content Safety F0."
echo "After you have SUBMITTED and finished all demos:  az group delete -n $RG --yes --no-wait"
