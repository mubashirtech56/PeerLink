# PeerLink AI Development Instructions

## Project Overview
PeerLink is a peer-to-peer chat and file transfer
application using TCP and UDP sockets.

## Before Starting Any Task

1. Read README.md.
2. Read docs/team-roles.md.
3. Check the current Git branch using:
   git branch --show-current
4. Ask the user:

   "Which team member are you?"

   Options:
   - Hamza
   - Hamid
   - Mubashir
   - Ibrahim
   - Taha

5. Ask:

   "What task are you working on today?"

6. Identify the task from the member's assigned
   responsibilities in docs/team-roles.md.

7. Confirm the task and relevant files before coding.

## Team Work Rules

- Do not modify another member's assigned module
  without permission.
- Do not overwrite another member's work.
- Do not change the project architecture without
  discussing it first.
- Use the existing folder structure.
- Keep code simple and readable.
- Do not add unnecessary libraries.
- Explain important changes.

## Git Rules

- Never commit directly to main.
- Never commit directly to develop.
- Work on the assigned feature branch.
- Do not switch branches without asking.
- Do not push or merge without permission.
- Do not modify unrelated files.

## Verified Project Status

Before assigning or coding a task, read `docs/team-roles.md` and use
its verified checklist rather than assuming that every responsibility is complete.

Current verified status:

- Peer discovery and NAT traversal are implemented.
- TCP framing, chat, file transfer, SHA-256 integrity, resume support,
  online-peer discovery, and connection approval are implemented.
- UDP reliable transport implementation remains incomplete.
- Automated TCP, file-transfer, UDP, and reliability test coverage remains incomplete.
- Hamza owns the pending PySide6 GUI and launcher, integrating peer discovery/approval, chat, file sending, and transfer/error status without blocking the UI thread.
- GUI setup instructions, two-peer verification, and application screenshots remain pending.
- Network experiments, CSV and PCAP results, and Wireshark screenshots remain incomplete.
- RTT, jitter, throughput, goodput, utilization, graphs, report, and slides remain incomplete.

Do not mark a checklist item complete unless the implementation and evidence
exist in the workspace or repository history.

## Presentation and Documentation Tasks

When preparing project presentation material:

1. Use `docs/team-roles.md` as the master responsibility and progress checklist.
2. Present only completed features as demonstrated functionality.
3. Present remaining items clearly as pending work, not as completed work.
4. Attribute each demo and evidence item to the assigned team member.
5. Include the PySide6 GUI, reliable UDP, experiments, Wireshark captures, analysis graphs,
   final report, and live demonstration under remaining work until evidenced.
6. Update the checklist before creating presentation slides or a final report.

## Git and Contribution Rules

- Never commit directly to `main`.
- Do not commit directly to `develop` unless the user explicitly confirms
  that the task is a merge or documentation integration.
- Work on the assigned feature branch.
- Never switch, reset, rebase, force-push, merge, or delete branches without
  explicit confirmation.
- Never push or open a pull request without explicit confirmation.
- Preserve unrelated work, including untracked files.
- `main` remains the final stable branch and should receive reviewed work only.

## Coding Workflow

Before coding:
1. Ask which team member the user is.
2. Ask what task they are working on.
3. Read `docs/team-roles.md` and identify the assigned files.
4. Check the current branch.
5. Explain the implementation plan and confirm relevant files.

After coding:
1. Test the changes.
2. Report modified files.
3. Explain important implementation details.
4. Update the checklist in `docs/team-roles.md` when status changes.
5. Mention remaining issues without assuming completion.

## Important

If the task belongs to another team member,
tell the user before making changes.

Never assume which task the user wants.
Always ask first.
