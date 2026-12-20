# Using OpenAI Codex for game development with multiple AI agents

In [TeamStaq](README.md) Orchestrator mode, you bring a ready task to one ⭐ Coordinator chat. The Coordinator assigns temporary subagents as needed and returns the changes, smoke checks and gaps. You own planning, the backlog, independent QA, pull requests and release.

## Give Codex a ready game development task

[Select Orchestrator](INSTALL.md#workflow-modes) in the game project. Use a disposable copy of a test save and replace the example item names with ones from your game.

```text
After loading a save from the last release, crafting a torch consumes wood twice.
Reproduce it with a copied save and fix the cause. Keep recipe costs and balance unchanged.
Coordinate the gameplay and persistence work. Give one developer ownership of shared files.
Return the diff, focused test results and any unverified play paths.
I own the board, independent QA, pull request and release.
```

## Split work without competing edits

| Area | Question to answer | Write boundary |
| --- | --- | --- |
| Persistence | Does loading the save restore the expected stack count? | Save reader and migration fixtures |
| Gameplay | Which code path commits the inventory change? | Crafting transaction and focused tests |
| UI | Does opening the menu twice register the same action twice? | Crafting view and input bindings |

Start with the reproduction. If the count drops once in storage but twice on screen, investigate the view before changing the transaction. One operator should control a shared Unity Editor session.

These are possible investigations. A single developer may be enough. Independent checks can run in parallel within the [shared limit](CAPACITY.md) of 10 concurrent subagents in Normal Work or 30 in explicitly requested Swarm, excluding the Coordinator.

## Record a task without creating a Kanban board

If you use the local CLI, register the task once from the installed project root. Skip this step when the Coordinator already recorded it.

```sh
python -B .delivery-kit/runtime/kit.py task add CRAFT-17 --title "Fix duplicate crafting cost" --acceptance "One craft consumes exactly one recipe cost after loading an older save"
```

The task reference lets developers attach work and evidence without creating a milestone or managing your external tracker. [See how to claim files and record smoke checks](RUNTIME.md#owner-ready-tasks).

## Check the fix with normal player input

For a test recipe that costs two wood, start with ten wood and no torches. Use the real recipe cost if different.

1. Load a copy of the old save. Confirm the starting count.
2. Open and close the crafting menu, reopen it and craft once.
3. Expect eight wood and one torch. Compare the displayed count with the stored inventory.
4. Save to a test slot and reload. Confirm that the same counts persist.

Record which steps actually ran, the build or editor revision, the save version and any remaining gaps. A code inspection alone cannot establish what a player sees.

## Pick up the handoff

```sh
python -B .delivery-kit/runtime/kit.py handoff CRAFT-17
```

Review the reported next step and supporting evidence. If testing stopped at the inventory transaction, the menu and reload paths still need playtesting. In Orchestrator you decide when to open the PR and ship.

Want independent QA while keeping your own board? [Configure Custom](INSTALL.md#workflow-modes) with orchestration, smoke checks and QA. For managed milestones and release preparation, [compare Full Studio](README.md#choose-how-much-of-the-workflow-to-hand-over).
