# TeamTasks Helm Chart

Helm chart for deploying TeamTasks application on OpenShift.

## Prerequisites

- OpenShift cluster 4.x or higher
- Helm 3.x installed
- `oc` CLI configured and logged in to your cluster

## Quick Start

### Install the chart

```bash
# Create a new project
oc new-project teamtasks

# Install the chart
helm install teamtasks ./helm/teamtasks

# Or with custom values
helm install teamtasks ./helm/teamtasks -f custom-values.yaml
```

### Access the application

```bash
# Get the route URL
oc get route teamtasks -o jsonpath='{.spec.host}'

# Open in browser
export ROUTE_HOST=$(oc get route teamtasks -o jsonpath='{.spec.host}')
echo "https://$ROUTE_HOST"
```

## Configuration

The following table lists the configurable parameters and their default values.

### Image Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `image.repository` | Image repository | `devopsteamsdb/devopsteamsdb` |
| `image.tag` | Image tag | `teamtasks_latest` |
| `image.pullPolicy` | Image pull policy | `IfNotPresent` |

### Deployment Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `replicaCount` | Number of replicas | `1` |
| `resources.limits.cpu` | CPU limit | `500m` |
| `resources.limits.memory` | Memory limit | `512Mi` |
| `resources.requests.cpu` | CPU request | `250m` |
| `resources.requests.memory` | Memory request | `256Mi` |

### Persistence Configuration

| Parameter | Description | Default |
|-----------|-------------|---------|
| `persistence.database.enabled` | Enable database persistence | `true` |
| `persistence.database.size` | Database PVC size | `1Gi` |
| `persistence.database.storageClass` | Storage class | `""` (default) |
| `persistence.uploads.enabled` | Enable uploads persistence | `true` |
| `persistence.uploads.size` | Uploads PVC size | `5Gi` |
| `persistence.uploads.storageClass` | Storage class | `""` (default) |

### Route Configuration (OpenShift)

| Parameter | Description | Default |
|-----------|-------------|---------|
| `route.enabled` | Enable OpenShift Route | `true` |
| `route.host` | Custom hostname | `""` (auto-generated) |
| `route.tls.enabled` | Enable TLS | `true` |
| `route.tls.termination` | TLS termination type | `edge` |

### Environment Variables, Sign-in and Keys

`env` is a list, and a custom value replaces the whole default list, so keep `FLASK_APP` in it. Keep secrets in a Kubernetes Secret:

```bash
oc create secret generic teamtasks-secrets \
  --from-literal=oidc-client-secret=<secret> \
  --from-literal=mcp-api-key=<key>
```

```yaml
# custom-values.yaml
route:
  host: teamtasks.apps.example.com
env:
  - name: FLASK_APP
    value: "app.py"
  - name: OIDC_ISSUER
    value: "https://keycloak.example.com/realms/my-realm"
  - name: OIDC_CLIENT_ID
    value: "teamtasks"
  - name: OIDC_CLIENT_SECRET
    valueFrom:
      secretKeyRef: {name: teamtasks-secrets, key: oidc-client-secret}
  - name: PUBLIC_URL        # The route terminates TLS, so the site cannot detect https by itself
    value: "https://teamtasks.apps.example.com"
  - name: SESSION_COOKIE_SECURE
    value: "1"
  - name: MCP_API_KEY
    valueFrom:
      secretKeyRef: {name: teamtasks-secrets, key: mcp-api-key}
  # Only when Keycloak uses an internal CA. Copy the PEM file to the database volume first.
  # - name: REQUESTS_CA_BUNDLE
  #   value: "/app/instance/ca.pem"
```

Settings saved in the admin page go to `/app/instance/settings.env` and win over these values.

### Health Checks

| Parameter | Description | Default |
|-----------|-------------|---------|
| `livenessProbe.initialDelaySeconds` | Liveness probe initial delay | `30` |
| `readinessProbe.initialDelaySeconds` | Readiness probe initial delay | `10` |

## Examples

### Custom hostname

```bash
helm install teamtasks ./helm/teamtasks \
  --set route.host=teamtasks.apps.mycluster.com
```

### Increase storage

```bash
helm install teamtasks ./helm/teamtasks \
  --set persistence.database.size=5Gi \
  --set persistence.uploads.size=20Gi
```

### Use specific storage class

```bash
helm install teamtasks ./helm/teamtasks \
  --set persistence.database.storageClass=fast-ssd \
  --set persistence.uploads.storageClass=standard
```

### Replicas

Keep `replicaCount` at 1. The database is a SQLite file on a single volume and is not safe to share between pods.

### Custom resource limits

```bash
helm install teamtasks ./helm/teamtasks \
  --set resources.limits.cpu=1000m \
  --set resources.limits.memory=1Gi
```

## Upgrading

Before the first upgrade to a version with sign-in, read [UPGRADING.md](../../UPGRADING.md): settings saved in the admin page of older versions live inside the pod and must be copied out first.

`teamtasks_latest` is a moving tag and the default pull policy is `IfNotPresent`, so a node may keep running the old image. Set a dated tag with `--set image.tag=<tag>`, or use `--set image.pullPolicy=Always` and then `oc rollout restart deployment/teamtasks`.

```bash
# Upgrade to new version
helm upgrade teamtasks ./helm/teamtasks

# Upgrade with new values
helm upgrade teamtasks ./helm/teamtasks -f new-values.yaml
```

## Uninstalling

```bash
# Uninstall the release
helm uninstall teamtasks

# Note: PVCs are not deleted automatically
# To delete PVCs:
oc delete pvc teamtasks-database teamtasks-uploads
```

## Backup and Restore

### Backup

```bash
# Backup database
oc exec deployment/teamtasks -- tar czf - /app/instance > db-backup.tar.gz

# Backup uploads
oc exec deployment/teamtasks -- tar czf - /app/uploads > uploads-backup.tar.gz
```

### Restore

```bash
# Restore database
cat db-backup.tar.gz | oc exec -i deployment/teamtasks -- tar xzf - -C /

# Restore uploads
cat uploads-backup.tar.gz | oc exec -i deployment/teamtasks -- tar xzf - -C /
```

## Troubleshooting

### Check pod status

```bash
oc get pods -l app.kubernetes.io/name=teamtasks
```

### View logs

```bash
oc logs -f deployment/teamtasks
```

### Check PVC status

```bash
oc get pvc
```

### Describe pod for events

```bash
oc describe pod -l app.kubernetes.io/name=teamtasks
```

### Access pod shell

```bash
oc exec -it deployment/teamtasks -- /bin/bash
```

## Security Considerations

- The chart is configured to work with OpenShift's security context constraints (SCC)
- Runs as non-root user
- Uses arbitrary UIDs as required by OpenShift
- TLS enabled by default on routes

## Support

For issues or questions:
1. Check the logs: `oc logs -f deployment/teamtasks`
2. Check pod events: `oc describe pod -l app.kubernetes.io/name=teamtasks`
3. Verify PVCs are bound: `oc get pvc`
