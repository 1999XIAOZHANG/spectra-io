# Security policy

## Supported versions

The project is pre-alpha. Security fixes land on `main` and ship with the next
patch of the current minor series.

| Version | Supported |
|---|---|
| 0.0.x | yes |

## Reporting a vulnerability

Please do **not** open a public issue. Use the repository private security
advisory form.

## Scope notes

Format parsers read untrusted binary input. We consider in scope:

- Buffer over-read or out-of-bounds access from a malformed file
- Excessive memory allocation from a crafted length field
- Path traversal when converting to an output path
- Executing embedded content (we never should)

Out of scope: vulnerabilities in vendor SDKs, and denial of service from
intentionally huge but well-formed files.