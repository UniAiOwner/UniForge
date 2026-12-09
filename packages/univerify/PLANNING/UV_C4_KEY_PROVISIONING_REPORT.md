# UV-C4 Production Key Architecture & Provisioning Report (`UV-C4.3`)

**Status:** **ARCHITECTURE & PROVIDER IMPLEMENTED; PRODUCTION KEY PROVISIONING PENDING FOUNDER AUTHORIZATION**
- **Key Provider (`packages/univerify/src/univerify/evidence/key_provider.py`):** `RestrictedFileKeyProvider` enforces POSIX `0o700` dir / `0o600` file permissions, owner UID check, and rejects non-POSIX `/media/` mounts (`KeyStorageError`).
- **Storage Evaluation:** No external HSM/KMS is provisioned on host; `RestrictedFileKeyProvider` on POSIX `ext4` (e.g. `~/.local/share/univerify/keys/`) is the verified transitional mechanism.
- **Authorization Gate (Section 3.2):** Real production private key generation/provisioning was **NOT** executed without explicit Founder/deployment-owner authorization (`C4-AC-03` = **PENDING**).
