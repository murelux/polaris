# Hysteria ACL

`hysteria/rule.acl` is deployed by GitHub Actions. The repository no longer uses a server-side pull script with a GitHub token.

## Workflow

- Workflow file: `.github/workflows/hysteria-acl-deploy.yaml`
- Triggers:
  - push to branch `av` when `hysteria/rule.acl` changes
  - manual `workflow_dispatch`
- Behavior:
  - uploads `hysteria/rule.acl` to the server over SSH
  - compares it with `/etc/hysteria/hy2-acl.acl`
  - replaces the file and restarts `hysteria-server.service` only when the ACL changed

## Required Secrets

Configure these repository secrets before enabling the workflow:

- `HYSTERIA_SSH_HOST`: server hostname or IP
- `HYSTERIA_SSH_PORT`: SSH port, usually `22`
- `HYSTERIA_SSH_USER`: SSH username
- `HYSTERIA_SSH_PRIVATE_KEY`: private key used by Actions
- `HYSTERIA_SSH_KNOWN_HOSTS`: pinned host key entry for strict host verification

Generate the `known_hosts` entry locally with a command like:

```bash
ssh-keyscan -p 22 your-server.example.com
```

Store the exact output in `HYSTERIA_SSH_KNOWN_HOSTS`.

## Server Requirements

- The SSH user must be `root`, or have passwordless `sudo` for:
  - writing `/etc/hysteria/hy2-acl.acl`
  - restarting `hysteria-server.service`
- `systemctl` must manage the target service on the server

## Security Note

The old pull-based script contained a hardcoded GitHub PAT and has been removed from the working tree. That token should be revoked immediately if it has not already been revoked, because removing the file does not remove exposure from git history or prior clones.
