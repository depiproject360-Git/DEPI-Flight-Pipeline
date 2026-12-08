targetScope = 'resourceGroup'

@description('Use a new resource group dedicated to the synthetic demo.')
param location string

@minLength(3)
@maxLength(24)
param vmName string = 'rahhal-demo'

@description('Review availability, quota and current price before deploying.')
param vmSize string = 'Standard_B4as_v2'

param adminUsername string = 'rahhaladmin'

@description('An existing operator SSH PUBLIC key only, never the private key.')
param sshPublicKey string

@description('Operator public IPv4 address without a CIDR suffix. SSH is restricted to /32.')
param operatorIpv4 string

@description('Globally unique within the selected Azure region.')
param dnsLabel string

@description('Daily fallback shutdown time HHmm in UTC; still manually deallocate after use.')
param shutdownTimeUtc string = '2100'

@description('Region supporting DevTestLab schedules; deployment validation must confirm the target VM is supported.')
param shutdownLocation string = location

@description('Enable only in a VM region supporting DevTestLab schedules. Otherwise install stop_guard.py.')
param useNativeShutdown bool = false

var tags = {
  project: 'rahhal'
  purpose: 'student-credit-demo'
}

resource nsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${vmName}-nsg'
  location: location
  tags: tags
  properties: {
    securityRules: [
      {
        name: 'operator-ssh'
        properties: {
          priority: 100
          protocol: 'Tcp'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: '${operatorIpv4}/32'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '22'
        }
      }
      {
        name: 'demo-web'
        properties: {
          priority: 110
          protocol: 'Tcp'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: 'Internet'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRanges: ['80', '443']
        }
      }
    ]
  }
}

resource vnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: '${vmName}-vnet'
  location: location
  tags: tags
  properties: {
    addressSpace: { addressPrefixes: ['10.42.0.0/16'] }
    subnets: [
      {
        name: 'demo'
        properties: {
          addressPrefix: '10.42.0.0/24'
          defaultOutboundAccess: false
          networkSecurityGroup: { id: nsg.id }
        }
      }
    ]
  }
}

resource publicIp 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${vmName}-ip'
  location: location
  tags: tags
  sku: { name: 'Standard' }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: { domainNameLabel: dnsLabel }
  }
}

resource nic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: '${vmName}-nic'
  location: location
  tags: tags
  properties: {
    ipConfigurations: [
      {
        name: 'primary'
        properties: {
          privateIPAllocationMethod: 'Dynamic'
          subnet: { id: '${vnet.id}/subnets/demo' }
          publicIPAddress: { id: publicIp.id }
        }
      }
    ]
  }
}

resource vm 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: vmName
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: {
    hardwareProfile: { vmSize: vmSize }
    osProfile: {
      computerName: vmName
      adminUsername: adminUsername
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            {
              path: '/home/${adminUsername}/.ssh/authorized_keys'
              keyData: sshPublicKey
            }
          ]
        }
      }
    }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: '0001-com-ubuntu-server-jammy'
        sku: '22_04-lts-gen2'
        version: 'latest'
      }
      osDisk: {
        name: '${vmName}-os'
        createOption: 'FromImage'
        diskSizeGB: 128
        managedDisk: { storageAccountType: 'StandardSSD_LRS' }
        deleteOption: 'Detach'
      }
    }
    networkProfile: {
      networkInterfaces: [{ id: nic.id }]
    }
  }
}

resource shutdown 'Microsoft.DevTestLab/schedules@2018-09-15' = if (useNativeShutdown) {
  name: 'shutdown-computevm-${vmName}'
  location: shutdownLocation
  tags: tags
  properties: {
    status: 'Enabled'
    taskType: 'ComputeVmShutdownTask'
    dailyRecurrence: { time: shutdownTimeUtc }
    timeZoneId: 'UTC'
    notificationSettings: { status: 'Disabled' }
    targetResourceId: vm.id
  }
}

resource stopRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = {
  name: guid(resourceGroup().id, 'rahhal-demo-self-deallocate')
  properties: {
    roleName: 'RahhalDemoStop-${uniqueString(resourceGroup().id)}'
    description: 'Read and deallocate the demo VM; no start, modify, delete or network permissions.'
    type: 'CustomRole'
    permissions: [
      {
        actions: [
          'Microsoft.Compute/virtualMachines/read'
          'Microsoft.Compute/virtualMachines/deallocate/action'
        ]
        notActions: []
      }
    ]
    assignableScopes: [resourceGroup().id]
  }
}

resource stopPermission 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(vm.id, stopRole.id)
  scope: vm
  properties: {
    roleDefinitionId: stopRole.id
    principalId: vm.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output vmId string = vm.id
output fqdn string = publicIp.properties.dnsSettings.fqdn
