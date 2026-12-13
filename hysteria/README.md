# Hysteria ACL

`hysteria/rule.acl` is the source ACL tracked in this repository.

The VPS deploys it by running a local scheduled pull script. The deployment script and its credentials live on the server, not in this repository.

## Repository Scope

- `hysteria/rules.yaml`: structured source rules (the only file to edit manually)
- `hysteria/hy-acl.py`: generator script that renders `hysteria/rule.acl`
- `hysteria/rule.acl`: generated ACL synced to the VPS
- This repository does not store:
  - VPS deployment scripts
  - GitHub tokens
  - SSH deployment secrets

## Deployment Model

- The VPS periodically downloads `hysteria/rule.acl` from the repository
- The VPS updates `/etc/hysteria/hy2-acl.acl`
- The VPS may restart `hysteria-server.service` after changes, depending on the local script

## Security Note

If an older local pull script ever contained a hardcoded GitHub PAT, that token should be revoked after replacement. Credentials should stay on the VPS only and should not be committed to this repository.
