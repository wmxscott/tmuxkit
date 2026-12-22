# README demo video

**Why:** a visitor should get tmuxkit in under a minute, and a blogger should have something to embed.

**What:** a GIF of about 45 seconds at the top of the README, which GitHub autoplays, and an MP4 of the same take.

**Approaches**

- Real agents in made-up repos (picked): authentic, at the cost of retakes and some usage.
- Scripted stand-ins that send real hook events: repeatable, but the agents' text is fake and viewers may notice.

**Agents:** Claude Code, Codex and Pi, the three switchboard supports.

**Story**

1. Open a new worktree session with wkt, and start Claude there.
2. Agents run in other sessions, and the sidebar's dots change live.
3. An agent asks a question: a card appears in the sidebar.
4. With the sidebar closed, the alert and the status bar's attention list name the session.
5. The picker jumps to that agent, and the question is answered.
6. The toolbar opens lazygit in a popup.

**Constraints**

- A private tmux server with its own home and config. The user's server, sessions and config are untouched.
- No name, email or real project in any frame. Claude Code's banner does show the plan's name.
- Agents do small jobs and ask questions, so no permission prompt has to be approved. Claude makes one small edit, in a made-up repo.
- The setup script and the recording script are kept in the repo, so the demo can be recorded again.
