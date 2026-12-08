# Security

mobile-journey-core reads and writes files in the folder it is given. Its model interface
sends what a caller asks (text and screenshots) to Claude, through the Claude Code
command on your machine or, only when you turn it on, the Anthropic API.

## Reporting a problem

Please report a vulnerability privately through GitHub: the repository's **Security** tab,
then **Report a vulnerability**. Do not open a public issue for it.

Useful to include: what you ran, what happened, and what should have happened. Examples of
what counts:

- a password or token ending up in a message, a log or the output files
- reading or writing files outside the folder it was given
- a crafted `book.json`, `steps.jsonl` or `app.toml` making it run a command
- an app id or package name reaching a shell unchecked

You will get an answer within a week. Fixes are released as soon as they are ready, and
the reporter is credited unless they prefer not to be.

## Supported versions

Only the latest release is supported.
