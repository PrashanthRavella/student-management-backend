# Azure infrastructure

`main.bicep` provisions a cost-conscious Azure deployment starting point for demo data:

- Azure Container Registry (Basic) with administrator credentials disabled
- Azure Container Apps environment and separate API/web applications
- A user-assigned managed identity with repository-reader access
- Repository-writer access for the GitHub Actions deployment identity
- Azure Database for PostgreSQL Flexible Server 17 and the application database
- TLS-only public ingress for both applications

The frontend calls `/api` on its own origin. Nginx proxies those requests to the API through the runtime `API_UPSTREAM` setting, so no deployment URL is baked into the JavaScript bundle.

## Initial deployment

The infrastructure workflow in the backend repository is the recommended entry point. It initially deploys Microsoft's public Container Apps placeholder image; the backend and frontend CD workflows replace those images after their first successful builds.

Create a protected GitHub environment named `production` in both repositories. Required environment secrets:

- `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` for OIDC
- `POSTGRES_ADMIN_PASSWORD` for the managed database

Required backend **repository-level** variables:

- `AZURE_RESOURCE_GROUP` (for example `rg-student-portal-prod`)
- `AZURE_LOCATION` (for example `centralus`)
- `AZURE_PREFIX` (3-16 lowercase characters, for example `studentportal`)
- `AZURE_DEPLOYMENT_PRINCIPAL_OBJECT_ID` (the Entra service principal object ID, not its client ID)

Before running the workflow, create the resource group, register the required providers, and grant the GitHub deployment service principal `Contributor` plus `Role Based Access Control Administrator` on that resource group. Resource-group scope avoids granting subscription-wide deployment rights.

After the infrastructure workflow finishes, copy its output names into repository-level variables in both repositories:

- `AZURE_ACR_NAME`
- `AZURE_BACKEND_APP_NAME` in the backend repository
- `AZURE_FRONTEND_APP_NAME` in the frontend repository

Repository scope is required for variables checked by a job-level `if`; environment secrets remain protected by `production`. Configure two Azure federated credentials to trust the exact environment subjects:

- `repo:PrashanthRavella/student-management-backend:environment:production`
- `repo:PrashanthRavella/student-management-frontend:environment:production`

The registry explicitly uses Azure's ABAC repository-permission mode. The Container Apps identity receives `Container Registry Repository Reader`; GitHub Actions receives `Container Registry Repository Writer`. Administrator registry credentials remain disabled.

This starting point is not suitable for personal, sensitive, or regulated student data: the API has no authentication, and PostgreSQL's `0.0.0.0` firewall rule accepts connections originating from Azure services outside this subscription. Add application authentication, a least-privilege database user, Container Apps VNet integration, and a private PostgreSQL endpoint before production use.
