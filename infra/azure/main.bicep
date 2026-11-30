// ClaimFlow on Azure Container Apps.
//
// Resources: Log Analytics (logs + JSON telemetry), Container Apps environment, Azure Files share
// for the SQLite database, backend app (internal ingress) and frontend app (public ingress, nginx
// proxies /api to the backend). Images are pulled from GitHub Container Registry.
//
// Deploy: see infra/azure/deploy.sh

@description('Azure region, e.g. westeurope (Netherlands) or swedencentral.')
param location string = resourceGroup().location

@description('Short prefix for resource names.')
param prefix string = 'claimflow'

@description('Backend container image, e.g. ghcr.io/<user>/claimflow-backend:latest')
param backendImage string

@description('Frontend container image, e.g. ghcr.io/<user>/claimflow-frontend:latest')
param frontendImage string

@secure()
@description('Anthropic API key (stored as a Container Apps secret, never in the image).')
param anthropicApiKey string

@secure()
@description('API key required by the backend (X-API-Key). nginx adds it for the frontend.')
param claimflowApiKey string = newGuid()

@description('User name for the password-protected app (HTTP basic auth on the frontend).')
param basicAuthUser string = 'claimflow'

@secure()
@description('Password for the app. Required: the public URL is never deployed without it.')
@minLength(12)
param basicAuthPassword string

var storageName = toLower('${prefix}${uniqueString(resourceGroup().id)}')

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: take(storageName, 24)
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
  }
}

resource fileService 'Microsoft.Storage/storageAccounts/fileServices@2023-05-01' = {
  parent: storage
  name: 'default'
}

resource share 'Microsoft.Storage/storageAccounts/fileServices/shares@2023-05-01' = {
  parent: fileService
  name: 'claimflow-data'
  properties: { shareQuota: 5 }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource envStorage 'Microsoft.App/managedEnvironments/storages@2024-03-01' = {
  parent: env
  name: 'claimflowdata'
  properties: {
    azureFile: {
      accountName: storage.name
      accountKey: storage.listKeys().keys[0].value
      shareName: share.name
      accessMode: 'ReadWrite'
    }
  }
}

resource backend 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-api'
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: {
        external: false // only reachable from inside the environment (frontend proxy)
        targetPort: 8000
      }
      secrets: [
        { name: 'anthropic-api-key', value: anthropicApiKey }
        { name: 'claimflow-api-key', value: claimflowApiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'api'
          image: backendImage
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'CLAIMFLOW_LLM_PROVIDER', value: 'anthropic' }
            { name: 'ANTHROPIC_API_KEY', secretRef: 'anthropic-api-key' }
            { name: 'CLAIMFLOW_API_KEY', secretRef: 'claimflow-api-key' }
            { name: 'CLAIMFLOW_DATABASE_PATH', value: '/data/claimflow.db' }
          ]
          volumeMounts: [{ volumeName: 'data', mountPath: '/data' }]
          probes: [
            {
              type: 'Liveness'
              httpGet: { path: '/api/health', port: 8000 }
              periodSeconds: 30
            }
          ]
        }
      ]
      volumes: [
        {
          name: 'data'
          storageType: 'AzureFile'
          storageName: envStorage.name
          // SQLite on an SMB share: 'nobrl' turns off SMB byte-range locks, which SQLite cannot use
          // ("database is locked" at startup); uid/gid = the non-root 'app' user of the image.
          mountOptions: 'nobrl,mfsymlinks,cache=none,uid=10001,gid=10001,dir_mode=0750,file_mode=0640'
        }
      ]
      // SQLite allows a single writer -> one replica. Move to PostgreSQL to scale out.
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

resource frontend 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${prefix}-web'
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8080
      }
      secrets: [
        { name: 'claimflow-api-key', value: claimflowApiKey }
        { name: 'basic-auth-password', value: basicAuthPassword }
      ]
    }
    template: {
      containers: [
        {
          name: 'web'
          image: frontendImage
          resources: { cpu: json('0.25'), memory: '0.5Gi' }
          env: [
            { name: 'API_UPSTREAM', value: 'https://${backend.properties.configuration.ingress.fqdn}' }
            { name: 'API_KEY', secretRef: 'claimflow-api-key' }
            { name: 'BASIC_AUTH_USER', value: basicAuthUser }
            { name: 'BASIC_AUTH_PASSWORD', secretRef: 'basic-auth-password' }
          ]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

output url string = 'https://${frontend.properties.configuration.ingress.fqdn}'
