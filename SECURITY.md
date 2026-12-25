# Security and privacy

ShareLog Scrub is a preview redaction helper. It works only on an explicitly provided regular text file; no network calls, host discovery, source deletion or original-log editing. Run it on copied files you are authorized to review, and manually inspect any intended sharing copy. A count-only preview does not certify privacy.

JSON Lines mode redacts decoded string values only. Keys and numeric identifiers can remain. It rejects malformed records before writing output. Rules intentionally cover only a narrow set: common ASCII emails, canonical IPv4 and specified literal strings. Unicode addresses, IPv6, credentials, paths, encoded data and indirect identifiers can remain. Avoid using redacted copies as original evidence.

Please report vulnerabilities privately through [GitHub private vulnerability reporting](https://github.com/harsh-h4x/sharelog-scrub/security/advisories/new), if available. Otherwise ask for a private reporting method without disclosing details. Do not submit private logs, proofs containing customer data, or credentials in public issues. Use synthetic reproductions. No compliance certification is claimed.

Supported releases: the current preview series only. This project is provided as-is under MIT.
