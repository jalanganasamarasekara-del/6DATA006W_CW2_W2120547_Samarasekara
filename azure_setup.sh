#!/usr/bin/env bash
# Run ONE section at a time from the Codespaces terminal (after `az login`):
#   export RG="<your existing resource group name>"
#   export SUFFIX="<short lowercase unique id, e.g. w1234567>"
#   bash azure_setup.sh providers | streaming-sink | eventhubs | cosmos | safety | aml
# Sections reuse YOUR existing resource group/storage account (nothing here recreates them).
set -euo pipefail
: "${RG:?export RG first (your resource group name)}"
: "${SUFFIX:?export SUFFIX first (lowercase letters/digits)}"
LOC=${LOC:-$(az group show -n "$RG" --query location -o tsv)}
section=${1:-help}

case "$section" in
providers)   # once per subscription; takes a few minutes
  for ns in Microsoft.Storage Microsoft.EventHub Microsoft.StreamAnalytics Microsoft.DocumentDB \
            Microsoft.Web Microsoft.Insights Microsoft.OperationalInsights Microsoft.EventGrid \
            Microsoft.MachineLearningServices Microsoft.CognitiveServices Microsoft.Databricks; do
    az provider register --namespace "$ns" --wait
  done ;;

streaming-sink)   # you already made bronze/silver/gold; this adds the 4th container
  : "${STORAGE_ACCOUNT:?export STORAGE_ACCOUNT}"; : "${STORAGE_KEY:?export STORAGE_KEY}"
  az storage fs create -n streaming-sink --account-name "$STORAGE_ACCOUNT" --account-key "$STORAGE_KEY" ;;

eventhubs)   # Phase 2 day only (billed per hour while it exists)
  az eventhubs namespace create -g "$RG" -n "ehns-bda-$SUFFIX" -l "$LOC" --sku Basic --capacity 1
  az eventhubs eventhub create -g "$RG" --namespace-name "ehns-bda-$SUFFIX" -n shop-events --partition-count 2
  echo "EVENTHUB_CONN_STR=$(az eventhubs namespace authorization-rule keys list -g "$RG" \
    --namespace-name "ehns-bda-$SUFFIX" -n RootManageSharedAccessKey --query primaryConnectionString -o tsv)" ;;

cosmos)
  az cosmosdb create -n "cosmos-bda-$SUFFIX" -g "$RG" --kind GlobalDocumentDB \
    --capabilities EnableServerless --default-consistency-level Session \
    --locations regionName="$LOC" failoverPriority=0 isZoneRedundant=False
  echo "COSMOS_ENDPOINT=$(az cosmosdb show -n "cosmos-bda-$SUFFIX" -g "$RG" --query documentEndpoint -o tsv)"
  echo "COSMOS_KEY=$(az cosmosdb keys list -n "cosmos-bda-$SUFFIX" -g "$RG" --query primaryMasterKey -o tsv)" ;;

safety)
  az cognitiveservices account create -n "cs-bda-$SUFFIX" -g "$RG" -l "$LOC" --kind ContentSafety --sku F0 --yes
  echo "CONTENT_SAFETY_ENDPOINT=$(az cognitiveservices account show -n "cs-bda-$SUFFIX" -g "$RG" --query properties.endpoint -o tsv)"
  echo "CONTENT_SAFETY_KEY=$(az cognitiveservices account keys list -n "cs-bda-$SUFFIX" -g "$RG" --query key1 -o tsv)" ;;

aml)   # Phase 4 day only
  az extension add -n ml -y
  az ml workspace create -n "mlw-bda-$SUFFIX" -g "$RG" -l "$LOC"
  az ml compute create --name cpu-cluster --type amlcompute --size Standard_DS3_v2 \
    --min-instances 0 --max-instances 1 --idle-time-before-scale-down 120 -g "$RG" -w "mlw-bda-$SUFFIX"
  echo "AML_WORKSPACE=mlw-bda-$SUFFIX" ;;

*) echo "Usage: bash azure_setup.sh providers|streaming-sink|eventhubs|cosmos|safety|aml"; exit 1 ;;
esac
echo "Copy any KEY=VALUE lines printed above into your .env file (never commit .env)."
