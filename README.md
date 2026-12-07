# plugin-github

A Stavrobot plugin that lets the agent run `gh` CLI commands against GitHub.

## Installation

Tell Stavrobot to install `github.com/stavrobot/plugin-github`. After installation, Stavrobot will ask you for a GitHub personal access token. You can create one at https://github.com/settings/tokens — grant it the scopes your use case requires (e.g. `repo` for repository access).

## Approvals

On a Stavrobot version that supports tool approvals, `run_command` needs your approval for every call, including read-only commands such as `issue list`, because any `gh` command can be run and the plugin cannot tell which ones are harmless. When the agent calls it, the command does not run until you approve, and Stavrobot sends you an approval request. You can approve that one call, or allow the tool as a whole for 1 hour, for 1 day, or always. While that permission is active, commands run without waiting; once it ends, every call needs your approval again. You can see and revoke approvals on the `/approvals` page of the web interface.

Older Stavrobot versions ignore this setting and run commands without asking.
