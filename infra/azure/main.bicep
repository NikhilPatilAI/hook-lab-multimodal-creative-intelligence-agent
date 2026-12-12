// Hook Lab on Azure (M14): Container Apps for web, API, worker and MCP server, Postgres Flexible
// Server with pgvector on a private subnet, Azure Files for uploads and model files, Key Vault for
// secrets, Container Registry for images, Log Analytics for logs. See docs/DEPLOY.md and ADR 0017.
//
// Two passes, because the apps need images in the registry this template creates:
//   1. deployApps=false  creates everything except the container apps
//   2. push the images, then deployApps=true with imageTag set
//
// Nothing here runs a GPU: Tier 0 and Tier 1 score on CPU in the worker (ADR 0016 on Tier 2).

targetScope = 'resourceGroup'

@description('Region. Central India is where the cost estimate in docs/COSTS.md was priced.')
param location string = 'centralindia'

@description('Short lower case prefix for resource names.')
@minLength(3)
@maxLength(12)
param prefix string = 'hooklab'

@description('Create the container apps (second pass, after the images are pushed).')
param deployApps bool = false

@description('Image tag pushed to the registry, normally the git commit SHA.')
param imageTag string = 'latest'

@description('Postgres administrator password. Pass it from a secret store, never a file.')
@secure()
@minLength(16)
param postgresPassword string

@description('32 random bytes, base64: seals OAuth tokens at rest (HOOKLAB_TOKEN_KEY).')
@secure()
param tokenKey string

@description('Optional Azure AI Foundry key for the LLM tier; empty keeps DEMO_MODE templates.')
@secure()
param azureApiKey string = ''

@description('Optional Azure AI Foundry endpoint, needed with azureApiKey.')
param azureApiBase string = ''

@description('Optional monid key for public channel counts (Ledger).')
@secure()
param monidApiKey string = ''

var suffix = uniqueString(resourceGroup().id)
var names = {
  logs: '${prefix}-logs'
  identity: '${prefix}-id'
  vnet: '${prefix}-vnet'
  registry: '${prefix}${suffix}'
  vault: '${prefix}-kv-${take(suffix, 8)}'
  storage: '${prefix}${take(suffix, 10)}'
  postgres: '${prefix}-pg-${take(suffix, 8)}'
  env: '${prefix}-env'
  web: '${prefix}-web'
  api: '${prefix}-api'
  worker: '${prefix}-worker'
  mcp: '${prefix}-mcp'
}
// The Container Apps infrastructure subnet. The API trusts X-Forwarded-For only from it, so rate
// limits see the visitor's IP and not the ingress proxy's (apps/api/src/hooklab_api/limits.py).
var appsSubnet = '10.40.0.0/23'
var dbSubnet = '10.40.2.0/24'
var roles = {
  acrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  secretsUser: '4633458b-17de-408a-b874-0445c86b69e6'
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: names.logs
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: 1 }
  }
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: names.identity
  location: location
}

resource vnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: names.vnet
  location: location
  properties: {
    addressSpace: { addressPrefixes: [ '10.40.0.0/16' ] }
    subnets: [
      {
        name: 'apps'
        properties: {
          addressPrefix: appsSubnet
          delegations: [ { name: 'apps', properties: { serviceName: 'Microsoft.App/environments' } } ]
        }
      }
      {
        name: 'db'
        properties: {
          addressPrefix: dbSubnet
          delegations: [ { name: 'db', properties: { serviceName: 'Microsoft.DBforPostgreSQL/flexibleServers' } } ]
        }
      }
    ]
  }
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: names.registry
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, identity.id, roles.acrPull)
  scope: registry
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.acrPull)
  }
}

// Uploads and model files. Azure Files is mounted into the containers, so the code's
// LocalStorage (key checks, no path escapes) works unchanged (ADR 0017).
resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: names.storage
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    supportsHttpsTrafficOnly: true
  }
}

resource files 'Microsoft.Storage/storageAccounts/fileServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource shares 'Microsoft.Storage/storageAccounts/fileServices/shares@2023-05-01' = [
  for share in [ 'uploads', 'weights', 'cache' ]: {
    parent: files
    name: share
    properties: { accessTier: 'Hot', shareQuota: 100 }
  }
]

resource privateDns 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: '${names.postgres}.private.postgres.database.azure.com'
  location: 'global'
}

resource privateDnsLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDns
  name: 'vnet'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

// No public endpoint: only the Container Apps subnet reaches the database.
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: names.postgres
  location: location
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: 'hooklab'
    administratorLoginPassword: postgresPassword
    storage: { storageSizeGB: 32, autoGrow: 'Enabled' }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
    network: {
      delegatedSubnetResourceId: vnet.properties.subnets[1].id
      privateDnsZoneArmResourceId: privateDns.id
      publicNetworkAccess: 'Disabled'
    }
  }
  dependsOn: [ privateDnsLink ]
}

// Alembic creates the extensions (M4); the server only has to allow them.
resource extensions 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2024-08-01' = {
  parent: postgres
  name: 'azure.extensions'
  properties: { value: 'VECTOR,PG_TRGM', source: 'user-override' }
}

resource database 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: postgres
  name: 'hooklab'
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
  dependsOn: [ extensions ]
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: names.vault
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
    enablePurgeProtection: null
  }
}

resource secretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(vault.id, identity.id, roles.secretsUser)
  scope: vault
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.secretsUser)
  }
}

var dsn = 'postgresql://hooklab:${uriComponent(postgresPassword)}@${postgres.properties.fullyQualifiedDomainName}:5432/hooklab?sslmode=require'
// Names are known from the parameters alone; values are filled in per secret.
var secretNames = concat(
  [ 'database-url', 'token-key' ],
  empty(azureApiKey) ? [] : [ 'azure-api-key' ],
  empty(monidApiKey) ? [] : [ 'monid-api-key' ]
)
var secretValues = {
  'database-url': dsn
  'token-key': tokenKey
  'azure-api-key': azureApiKey
  'monid-api-key': monidApiKey
}

resource secrets 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = [
  for name in secretNames: {
    parent: vault
    name: name
    properties: { value: secretValues[name] }
  }
]

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: names.env
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
    vnetConfiguration: {
      infrastructureSubnetId: vnet.properties.subnets[0].id
      internal: false
    }
    workloadProfiles: [ { name: 'Consumption', workloadProfileType: 'Consumption' } ]
  }
}

resource envShares 'Microsoft.App/managedEnvironments/storages@2024-03-01' = [
  for share in [ 'uploads', 'weights', 'cache' ]: {
    parent: env
    name: share
    properties: {
      azureFile: {
        accountName: storage.name
        accountKey: storage.listKeys().keys[0].value
        shareName: share
        accessMode: share == 'weights' ? 'ReadOnly' : 'ReadWrite'
      }
    }
    dependsOn: [ shares ]
  }
]

// Shared by the Python apps: one image, different commands.
var pythonImage = '${registry.properties.loginServer}/hooklab-python:${imageTag}'
var webUrl = 'https://${names.web}.${env.properties.defaultDomain}'
var mcpUrl = 'https://${names.mcp}.${env.properties.defaultDomain}'
var appSecrets = [
  for name in secretNames: {
    name: name
    keyVaultUrl: 'https://${names.vault}${environment().suffixes.keyvaultDns}/secrets/${name}'
    identity: identity.id
  }
]
var pythonEnv = concat(
  [
    { name: 'HOOKLAB_DATABASE_URL', secretRef: 'database-url' }
    { name: 'HOOKLAB_TOKEN_KEY', secretRef: 'token-key' }
    { name: 'HOOKLAB_DEMO_MODE', value: empty(azureApiKey) ? 'true' : 'false' }
    { name: 'HOOKLAB_LOG_LEVEL', value: 'INFO' }
    { name: 'HOOKLAB_WEB_PUBLIC_URL', value: webUrl }
    { name: 'HOOKLAB_TRUSTED_PROXIES', value: '["${appsSubnet}"]' }
  ],
  empty(azureApiKey)
    ? []
    : [
        { name: 'HOOKLAB_AZURE_API_KEY', secretRef: 'azure-api-key' }
        { name: 'HOOKLAB_AZURE_API_BASE', value: azureApiBase }
      ],
  empty(monidApiKey) ? [] : [ { name: 'HOOKLAB_MONID_API_KEY', secretRef: 'monid-api-key' } ]
)
var mounts = [
  { volumeName: 'uploads', mountPath: '/data/storage' }
  { volumeName: 'weights', mountPath: '/app/data/models' }
  { volumeName: 'cache', mountPath: '/models' }
]
// The image runs as uid 10001 (infra/docker/python.Dockerfile); SMB mounts take their owner here.
var volumes = [
  for share in [ 'uploads', 'weights', 'cache' ]: {
    name: share
    storageName: share
    storageType: 'AzureFile'
    mountOptions: 'uid=10001,gid=10001,dir_mode=0750,file_mode=0640,nobrl'
  }
]
var registries = [ { server: registry.properties.loginServer, identity: identity.id } ]
var managedIdentity = {
  type: 'UserAssigned'
  userAssignedIdentities: { '${identity.id}': {} }
}

resource api 'Microsoft.App/containerApps@2025-01-01' = if (deployApps) {
  name: names.api
  location: location
  identity: managedIdentity
  properties: {
    environmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: {
      // Internal only: the web app's server talks to it by name inside the environment.
      ingress: { external: false, targetPort: 8000, transport: 'http' }
      secrets: appSecrets
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'api'
          image: pythonImage
          command: [ 'uvicorn', 'hooklab_api.main:app', '--host', '0.0.0.0', '--port', '8000' ]
          env: pythonEnv
          resources: { cpu: json('1.0'), memory: '2Gi' }
          volumeMounts: mounts
          probes: [
            {
              type: 'Readiness'
              httpGet: { path: '/readyz', port: 8000 }
              initialDelaySeconds: 10
              periodSeconds: 10
            }
          ]
        }
      ]
      volumes: volumes
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
  dependsOn: [ acrPull, secretsUser, secrets, envShares, database ]
}

// The queue lives in Postgres (ADR on boring infra): KEDA wakes the worker when a job is queued
// and lets it scale back to zero after the cooldown.
resource worker 'Microsoft.App/containerApps@2025-01-01' = if (deployApps) {
  name: names.worker
  location: location
  identity: managedIdentity
  properties: {
    environmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: {
      secrets: appSecrets
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'worker'
          image: pythonImage
          command: [ 'hooklab-worker' ]
          env: pythonEnv
          resources: { cpu: json('2.0'), memory: '4Gi' }
          volumeMounts: mounts
        }
      ]
      volumes: volumes
      scale: {
        minReplicas: 0
        maxReplicas: 2
        cooldownPeriod: 300
        pollingInterval: 15
        rules: [
          {
            name: 'queued-jobs'
            custom: {
              type: 'postgresql'
              metadata: {
                query: 'SELECT count(*) FROM jobs WHERE status IN (\'queued\', \'running\')'
                targetQueryValue: '1'
                activationTargetQueryValue: '0'
              }
              auth: [ { secretRef: 'database-url', triggerParameter: 'connection' } ]
            }
          }
        ]
      }
    }
  }
  dependsOn: [ acrPull, secretsUser, secrets, envShares, api ]
}

resource mcp 'Microsoft.App/containerApps@2025-01-01' = if (deployApps) {
  name: names.mcp
  location: location
  identity: managedIdentity
  properties: {
    environmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: {
      ingress: { external: true, targetPort: 8001, transport: 'http', allowInsecure: false }
      secrets: appSecrets
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'mcp'
          image: pythonImage
          command: [ 'hooklab-mcp' ]
          env: concat(pythonEnv, [
            { name: 'HOOKLAB_MCP_HOST', value: '0.0.0.0' }
            { name: 'HOOKLAB_MCP_PORT', value: '8001' }
            { name: 'HOOKLAB_MCP_PUBLIC_URL', value: mcpUrl }
          ])
          resources: { cpu: json('0.5'), memory: '1Gi' }
          volumeMounts: mounts
        }
      ]
      volumes: volumes
      scale: { minReplicas: 0, maxReplicas: 1 }
    }
  }
  dependsOn: [ acrPull, secretsUser, secrets, envShares, api ]
}

resource web 'Microsoft.App/containerApps@2025-01-01' = if (deployApps) {
  name: names.web
  location: location
  identity: managedIdentity
  properties: {
    environmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: {
      ingress: { external: true, targetPort: 3000, transport: 'http', allowInsecure: false }
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'web'
          image: '${registry.properties.loginServer}/hooklab-web:${imageTag}'
          env: [
            { name: 'HOOKLAB_API_URL', value: 'http://${names.api}' }
            { name: 'HOOKLAB_MCP_URL', value: '${mcpUrl}/mcp' }
          ]
          resources: { cpu: json('0.5'), memory: '1Gi' }
        }
      ]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
  dependsOn: [ acrPull, api ]
}

output registryServer string = registry.properties.loginServer
output registryName string = registry.name
output webUrl string = webUrl
output mcpUrl string = mcpUrl
output storageAccount string = storage.name
