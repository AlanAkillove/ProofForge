# Security Policy

## Supported Versions

ProofForge is pre-1.0. Security fixes apply to the latest development branch until formal releases begin.

## Reporting a Vulnerability

Please do not open a public issue for a vulnerability that could expose users to risk.

Report privately through the maintainer contact channel for the repository. Include:

- affected files or commands;
- reproduction steps;
- expected impact;
- suggested fix, if known.

## Scope

Relevant security issues include:

- scripts that execute untrusted input unsafely;
- validators that can be bypassed in dangerous ways;
- plugin packaging issues;
- malicious or misleading example artifacts;
- unsafe guidance that could cause users to trust unverified mathematical claims.

Mathematical mistakes that do not create a security risk should be reported as normal issues.
