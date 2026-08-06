# Azure infrastructure

`main.bicep` provisions a small production-ready starting point:

- Azure Container Registry (Basic) with administrator credentials disabled
- Azure Container Apps environment and separate API/web applications
- A user-assigned managed identity with `AcrPull` access
- Azure Database for PostgreSQL Flexible Server 17 and the application database
- TLS-only public ingress for both applications

The frontend calls `/api` on its own origin. Nginx proxies those requests to the API through the runtime `API_UPSTREAM` setting, so no deployment URL is baked into the JavaScript bundle.

## Initial deployment

The infrastructure workflow in the backend repository is the recommended entry point. It initially deploys Microsoft's public Container Apps placeholder image; the backend and frontend CD workflows replace those images after their first successful builds.

Required GitHub environment secrets:

- `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` for OIDC
- `POSTGRES_ADMIN_PASSWORD` for the managed database

Required backend repository variables:

- `AZURE_RESOURCE_GROUP` (for example `rg-student-portal-prod`)
- `AZURE_LOCATION` (for example `centralus`)
- `AZURE_PREFIX` (3-16 lowercase characters, for example `studentportal`)

After the infrastructure workflow finishes, copy its output names into both repositories:

- `AZURE_ACR_NAME`
- `AZURE_BACKEND_APP_NAME` in the backend repository
- `AZURE_FRONTEND_APP_NAME` in the frontend repository

Use a protected GitHub environment named `production` for these secrets and variables. Configure the Azure federated credential to trust that environment (`repo:OWNER/REPO:environment:production`) for each repository.

The PostgreSQL firewall rule allows connections originating from Azure services. For stricter network isolation, add Container Apps workload-profile VNet integration and a private PostgreSQL endpoint before storing sensitive or regulated data.
