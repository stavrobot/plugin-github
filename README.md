# plugin-github

A Stavrobot plugin that lets the agent run `gh` CLI commands against GitHub.

## Installation

Tell Stavrobot to install `github.com/stavrobot/plugin-github`. After installation, Stavrobot will ask you for a GitHub personal access token. You can create one at https://github.com/settings/tokens — grant it the scopes your use case requires (e.g. `repo` for repository access).

## Approvals

On a Stavrobot version that supports tool approvals, `run_command` asks for your approval per *top-level* `gh` command. The agent passes the top-level command (for example `repo`) in `command` and the rest (for example `list --limit 5`) in `arguments`, and the approval is keyed on `command` alone. You can approve a single call, or allow that command for 1 hour, for 1 day, or always: if you always allow `repo`, every later `gh repo ...` call runs without waiting, while `gh api ...` still asks. Approvals granted to the whole tool before this change no longer apply, so the agent asks again the first time.

Allowing a command allows all of its subcommands, including destructive ones. Allowing `repo` covers `repo delete --yes` and `repo edit --visibility public`, and allowing `api` covers every API call. Some commands give full control of the plugin when allowed: `extension` and `alias` can run any program, `gist clone` passes git flags after `--` the same way `repo clone` does, and commands that download files to a path you choose (such as `release download`, `run download`, `attestation download` and `codespace cp`) can overwrite the plugin's own files, including the cached `gh` binary that every later call runs. Only allow a command for as long as you are comfortable with that, and use one-call approval for anything else. The `command` value must be a single lowercase top-level name; the plugin rejects anything carrying arguments.

The plugin refuses `gh repo clone`, `gh repo fork` and `gh repo sync` when they are given git flags after `--` (as in `gh repo clone owner/repo -- -c core.sshCommand=...`). Those flags are passed straight to `git`, and some of them can run an arbitrary program that would have access to the token, which would make an always-approval of `repo` equivalent to approving arbitrary execution.

Each call runs `gh` with a new, empty home and working directory, which is deleted after the call. So `gh` config, aliases, extensions and cloned repositories do not carry over to later calls. This stops one approved call from changing what a later call of another command does through those, for example by setting an alias named `repo something` that runs a shell command. It does not stop a command from writing files elsewhere on the plugin's filesystem; see the list of downloading commands above.

You can see and revoke approvals on the `/approvals` page of the web interface.

Older Stavrobot versions ignore this setting and run commands without asking.
