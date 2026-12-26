# Security Policy

The Carpentries takes the security of AMY and the data it holds seriously. Thank you for helping keep
it and its users safe.

## Supported Versions

AMY is developed as a single hosted application. Security fixes are made only to the latest release
(the `main` branch, deployed to production) and to the `develop` branch. Older releases will not receive
fixes.

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues, pull requests or
discussions.**

Instead, report it privately using GitHub's
[private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability):
go to the [Security tab](https://github.com/carpentries/amy/security) of this repository and click
**Report a vulnerability**, or open the [report form](https://github.com/carpentries/amy/security/advisories/new)
directly. Only you and the AMY maintainers can see the report.

Please include as much of the following as you can:

* the type of issue (for example: cross-site scripting, SQL injection, authentication or authorization
  bypass, information disclosure),
* the affected URL(s), view(s), API endpoint(s) or source file(s),
* the version or commit of AMY affected, if known,
* step-by-step instructions to reproduce the issue,
* proof-of-concept or exploit code, if available,
* the impact of the issue, including how an attacker could exploit it.

## What to Expect

* We will acknowledge your report as soon as we can.
* We will investigate, keep you informed of our progress, and may ask you for more details.
* Once the issue is fixed, we will let you know. With your permission, we are happy to credit you for the
  discovery.

Please give us a reasonable amount of time to address the issue before disclosing it publicly.

## Guidelines for Security Research

When looking for vulnerabilities, please:

* only test against a local instance of AMY (see [README.md](README.md) for setup instructions), not
  against The Carpentries' production or test servers,
* never access, modify or delete data that does not belong to you,
* avoid actions that could degrade the service for others, such as denial-of-service or automated
  scanning of our servers,
* not use social engineering, phishing or physical attacks against The Carpentries' staff, community
  members or infrastructure.

If you accidentally come across personal data while investigating, stop, do not keep or share it, and
tell us in your report.

We will not pursue legal action against anyone who reports a vulnerability in good faith and follows
these guidelines.

## Out of Scope

* Vulnerabilities in third-party dependencies that are already public and tracked upstream (though
  please let us know if AMY is affected in a way we may have missed),
* reports from automated tools without a demonstrated, exploitable impact,
* missing security headers or best practices without a concrete security impact,
* issues in other Carpentries websites or services, which are not covered by this policy.

Thank you for helping keep AMY and The Carpentries community safe!
