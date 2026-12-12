# Deploying Hook Lab

Two ways to run Hook Lab for real users. Costs for both are in [COSTS.md](COSTS.md); the design choices are in [ADR 0017](adr/0017-azure-deployment.md). Neither has been deployed for public use yet: the single VM path was run end to end on a throwaway VM (`evals/results/make_demo.json`), the Container Apps path compiles but has not been deployed.

Spend only Azure credits: check the subscription's credit balance and the cost estimate before creating anything, and delete what you do not keep.

## Option A: one VM with Docker Compose (cheapest at steady volume)

What was measured: a fresh Ubuntu 24.04 Standard_D4s_v5 with only Docker and make, `make demo` finished in 552 s and the Playwright smoke and agent specs passed.

```bash
# on the VM, as a normal user in the docker group
git clone <this repo> hooklab && cd hooklab
cp .env.example .env                       # set POSTGRES_PASSWORD and HOOKLAB_TOKEN_KEY; keys optional
mkdir -p data/models                       # copy trained tier0/ and tier1/ here (never commit them)
make demo                                  # builds, migrates, seeds sample reports, prints the login
```

Then put a TLS reverse proxy (Caddy or nginx with Let's Encrypt) in front of port 3000, and keep ports 8000 and 5432 closed to the internet; Compose already binds them to 127.0.0.1. Back up the `pgdata` and `storage` volumes nightly (for example `docker run --rm -v hooklab_pgdata:/v -v $PWD:/b busybox tar czf /b/pgdata.tgz -C /v .` after a `pg_dump`), since a single VM has no managed backups.

## Option B: Azure Container Apps (scales to zero)

`infra/azure/main.bicep` creates: a virtual network, Container Registry (Basic), Postgres Flexible Server (B1ms, private), Key Vault, a storage account with three file shares, Log Analytics, a Container Apps environment and four apps (web public, API internal, worker on a queue scaler, MCP public).

### One time setup

1. Resource group in Central India: `az group create -n hooklab-prod -l centralindia`.
2. An Entra app registration with a federated credential for this repository's `production` environment, and Contributor plus User Access Administrator on the resource group (the template assigns AcrPull and Key Vault Secrets User to its own identity).
3. A GitHub environment named `production` with required reviewers.
4. Environment secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `HOOKLAB_POSTGRES_PASSWORD` (16+ characters), `HOOKLAB_TOKEN_KEY` (32 random bytes, base64: `python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"`). Optional: `HOOKLAB_AZURE_API_KEY` and `HOOKLAB_AZURE_API_BASE` (turn DEMO_MODE off), `HOOKLAB_MONID_API_KEY`. Variable: `AZURE_RESOURCE_GROUP`.

### Each deploy

Actions, `deploy`, Run workflow, type `deploy`, then approve it in the environment. The workflow deploys the infrastructure, builds and pushes both images tagged with the commit SHA, deploys the apps on them and checks that the web app answers. The run summary prints the web URL.

### After the first deploy

Upload the trained weights once (they are never in an image or in git):

```bash
az storage file upload-batch --account-name <storageAccount output> \
  --destination weights --source data/models --auth-mode login
```

Then restart the worker revision. Without the weights the product works and every report says the score is unavailable and why.

### Check it

* The web URL loads, sign up works, a synthetic fixture (`make fixtures`) uploads and gets a report.
* `az containerapp logs show -n hooklab-worker -g hooklab-prod --follow` shows the job.
* After 5 idle minutes the worker has 0 replicas (`az containerapp replica list`).

### Tear down

`az group delete -n hooklab-prod` removes everything, including the database. Key Vault is soft deleted for 7 days.

## Not covered yet

* A custom domain and its certificate (Container Apps managed certificates work once DNS points at the web app).
* Tier 2 serving on a GPU (ADR 0016).
* Google sign-in for the Ledger needs a Google Cloud OAuth client (ADR 0015); without it the Ledger runs on public counts.
