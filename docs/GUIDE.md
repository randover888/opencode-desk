# Your first project

## Try one task

1. Start [Ollama](MODELS.md#ollama) with a tool-capable model or [connect a provider](MODELS.md#automated-agents). Use an empty folder or a disposable Git branch.
2. Open **Queue → New task → Change**. Select a folder and click **Choose folder**. Select **Builder**, choose a model and enter a short name and the following instruction.

   > Create hello.txt containing only the line Hello Desk. Read it back and report what you verified.

3. Choose **Model source**, confirm any provider use and click **Queue task**. Watch the task’s model choice, tool activity and result. Open **Editor → Open folder** to check the saved file yourself. If the task fails, expand its error and inspect the workspace before retrying.

## Plan a project and check its outputs

Choose **Goals → New goal**, name the project, click **Change** to select a trusted folder, and leave planning and independent review enabled. Under **Model source**, choose Ollama or [route some or all roles to a connected account](MODELS.md#automated-agents). Try the following goal.

> Write calc.py with a pure Python function add(a, b) that returns the sum of two integers. Assign a builder and a separate reviewer. The reviewer should read the saved file and verify the result.

Enter `calc.py` under **Required files**. For a first run, use **Review and syntax only**. Desk checks declared outputs are nonempty regular files and checks Python and JSON syntax. To test behavior, select **Python function tests or file dependencies** and paste this JSON into **JSON test plan**.

```json
{
  "tests": [
    {"call": "calc.add", "args": [2, 3], "expected": 5},
    {"call": "calc.add", "args": [-4, 4], "expected": 0}
  ]
}
```

Use simple top-level functions in flat Python files. The optional runner executes declared code in a restricted child on the controller with time limits. It can copy declared remote files to the Mac for checking. Use only trusted code and fixtures. The Fleet option is a specialized simulation exercise, not a general project test command.

Keep the default limit of six automatic assignments. A budget of at least five reserves room for a repair and another review. Executable checks with nine or more can allow two repair cycles. Uncheck **Start when queued** if you want to review the project before starting. Click **Create goal**.

A lane is one agent assignment. Planners and reviewers can inspect files. Builders, test engineers and writers can change them. **Add agent** lets you specify another assignment, folder, model, skill and prerequisites. Follow the decisions log to see which model was used. A separate review can use the same model in a fresh session.

Desk can schedule up to three lanes, with one Ollama inference slot per device. Provider tasks can run concurrently within that three-lane limit. Conflicting writes wait. A delegated model can be reassigned when unavailable. Automatic selection can retry another eligible Ollama provider after an initial HTTP server rejection before any work. Explicit pins stay fixed. Review diffs and run your own project tests before shipping.

## Everyday controls

- **Overview** (⌘0) shows device readings, Ollama status and recent chats. **Activity** shows this session’s service changes and controller catalog latency.
- **Chats** (⌘1 for this Mac, ⌘2 for paired Windows, ⌘3 for a paired Mac) lets you search with ⌘K and resume with ⌘Return. **Live** switches between active terminals. Disconnecting can interrupt work.
- **Editor** opens UTF-8 text up to 512 KiB. Use ⌘F, Diff and ⌘S. Handle conflicts before overwriting. Drafts do not survive quitting. Agents see saved files.
- **Skills** lists five included instruction sets and compatible user skills. **Check integrations** invokes the local OpenCode MCP check. Configured integrations may start programs and contact outside services.
- **Research** reads local Obsidian vault metadata and Zotero collection counts. It uses the default vault registry and Zotero’s local API or default database. Opening the view can request file access.
- **Pause queue** prevents new starts. **Cancel** requests a stop. Keep the controller awake. Pending work can resume on launch. Interrupted work needs manual review and retry. Refresh with ⌘R.
