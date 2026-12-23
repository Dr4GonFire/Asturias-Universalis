# EU4 modding notes (verify against current wiki/version)

- Local pointer file `Documents/Paradox Interactive/Europa Universalis IV/mod/asturias_universalis.mod` with
  `name`, `path="C:/.../asturias-universalis/mod/asturias_universalis"`, `supported_version`, tags,
  and every `replace_path` line from `descriptor.mod` (copy them again whenever that file changes).
- Inside the mod folder: `descriptor.mod` (used for Workshop upload), `thumbnail.png`.
- Use `replace_path = "..."` lines to drop vanilla folders you fully replace.
- Launch with `-debug`; read `logs/error.log` after every change.
- Mod folder skeleton is already under `mod/asturias_universalis/`.
