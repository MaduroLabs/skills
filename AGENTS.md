# Repository Workflow Policy

- Git operations: use native Git commands.
- GitHub operations: use the available GitHub integration API or GitHub CLI.
- If the integration API fails because of insufficient permissions, attempt the equivalent authenticated GitHub CLI operation.
- Use `git push` for branch delivery.
- Use `gh pr create` for pull request creation.
- Use `gh pr edit` for pull request metadata updates.
- Use `gh pr view` and `gh pr checks` for verification.
- Verify the result after every remote mutation.
- Do not report an operation as blocked until applicable authorized alternatives have been checked.
- Never bypass authentication, repository permissions, branch protection, or human approval requirements.
- Never expose credentials or authentication tokens.
