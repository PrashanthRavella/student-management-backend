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

Run the initial infrastructure deployment interactively from an authenticated administrator workstation. This keeps broad resource-creation and role-assignment permissions out of GitHub Actions. The template initially deploys Microsoft's public Container Apps placeholder image; the backend and frontend CD workflows replace those images after their first successful builds.

Create a protected GitHub environment named `production` in both repositories. Required environment secrets:

- `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` for OIDC
- `POSTGRES_ADMIN_PASSWORD` in the backend repository for the initial managed-database deployment

The interactive deployment takes these values as Bicep parameters:

- `AZURE_RESOURCE_GROUP` (for example `rg-student-portal-prod`)
- `AZURE_LOCATION` (for example `centralus`)
- `AZURE_PREFIX` (3-16 lowercase characters, for example `studentportal`)
- `AZURE_DEPLOYMENT_PRINCIPAL_OBJECT_ID` (the Entra service principal object ID, not its client ID)

Before deploying, create the resource group and register the required providers. Run `az deployment group what-if` and review the resource changes before `az deployment group create`. The signed-in administrator creates the narrowly scoped assignments declared by Bicep: repository-writer access on one registry and Container Apps Contributor on only the two application resources. GitHub Actions receives no subscription-wide or resource-group-wide Contributor access.

After the infrastructure deployment finishes, copy its output names into repository-level variables in both repositories:

- `AZURE_RESOURCE_GROUP`
- `AZURE_ACR_NAME`
- `AZURE_BACKEND_APP_NAME` in the backend repository
- `AZURE_FRONTEND_APP_NAME` in the frontend repository

Repository scope is required for variables checked by a job-level `if`; environment secrets remain protected by `production`. Configure two Azure federated credentials to trust the exact environment subjects:

- `repo:PrashanthRavella/student-management-backend:environment:production`
- `repo:PrashanthRavella/student-management-frontend:environment:production`

The registry explicitly uses Azure's ABAC repository-permission mode. The Container Apps identity receives `Container Registry Repository Reader`; GitHub Actions receives `Container Registry Repository Writer` on that registry and `Container Apps Contributor` on only the API and web apps. Administrator registry credentials remain disabled.

This starting point is not suitable for personal, sensitive, or regulated student data: the API has no authentication, and PostgreSQL's `0.0.0.0` firewall rule accepts connections originating from Azure services outside this subscription. Add application authentication, a least-privilege database user, Container Apps VNet integration, and a private PostgreSQL endpoint before production use.
