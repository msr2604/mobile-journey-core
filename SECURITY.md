# Security

mobile-journey-core reads and writes files in the folder it is given. Its model interface
sends what a tool asks (text and screenshots) to Claude. It goes through the `claude`
command on your machine, or the Anthropic API if you turn that on.

How calls are boxed in: [docs/model-backends.md](docs/model-backends.md).
What is sent where: [docs/what-leaves-your-machine.md](docs/what-leaves-your-machine.md).

## Reporting a problem

Please report a vulnerability privately through GitHub: the repository's **Security** tab,
then **Report a vulnerability**. Do not open a public issue for it.

Say what you ran, what happened, and what should have happened. Examples of what counts:

- a password or token ending up in a message, a log or the output files
- reading or writing files outside the folder it was given
- a crafted `book.json`, `steps.jsonl` or `app.toml` making it run a command
- an app id or package name reaching a shell unchecked
- a web search or page read getting past the search guard

You will get an answer within a week. Fixes are released when ready. The reporter is
credited unless they prefer not to be.

## Supported versions

Only the latest release is supported.
